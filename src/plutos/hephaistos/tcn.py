#
# hephaistos/tcn.py
#
# The network of the pattern recognition (N038): a temporal convolutional network (TCN)
# for each level of the pyramid, a convolution over the price bins of the volume profile and a common head.
# FootprintNet: only the volume profiles without scale, with the same profile branches and head (N043).
#

import torch
from torch import nn


class CausalConv1d(nn.Conv1d):
    """ a 1d convolution that only sees the past: padded on the left, the output at t depends on t, t-d, t-2d, ... """

    def __init__(self, in_channels: int, out_channels: int, kernel_size: int, dilation: int = 1):
        super().__init__(in_channels, out_channels, kernel_size, dilation=dilation)
        self.left = (kernel_size - 1) * dilation

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return super().forward(nn.functional.pad(x, (self.left, 0)))


class TemporalBlock(nn.Module):
    """ two causal convolutions with ReLU and dropout, plus a residual connection (the block learns a correction) """

    def __init__(self, in_channels: int, out_channels: int, dilation: int, kernel_size: int = 3, dropout: float = 0.1):
        super().__init__()
        self.net = nn.Sequential(
            CausalConv1d(in_channels, out_channels, kernel_size, dilation), nn.ReLU(), nn.Dropout(dropout),
            CausalConv1d(out_channels, out_channels, kernel_size, dilation), nn.ReLU(), nn.Dropout(dropout))
        self.residual = nn.Conv1d(in_channels, out_channels, 1) if in_channels != out_channels else nn.Identity()

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return torch.relu(self.net(x) + self.residual(x))


class SequenceBranch(nn.Module):
    """ a level of the pyramid: input (batch, time, features), output the state at the last time step (batch, channels)

    Each block with kernel 3 and dilation d looks 4*d steps further back: three blocks with dilation 1, 2 and 4
    see 29 time steps, the whole window of 29 candles (two blocks with dilation 1 and 2 would only see 13).
    """

    def __init__(self, in_channels: int, channels: int = 32, dilations: tuple[int, ...] = (1, 2, 4), dropout: float = 0.1):
        super().__init__()
        blocks, c = [], in_channels
        for d in dilations:
            blocks.append(TemporalBlock(c, channels, d, dropout=dropout))
            c = channels
        self.blocks = nn.Sequential(*blocks)

    def sequence(self, x: torch.Tensor) -> torch.Tensor:
        """ the outputs at every time step (batch, channels, time) """
        return self.blocks(x.transpose(1, 2))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.sequence(x)[..., -1]


class ProfileBranch(nn.Module):
    """ the volume profile: input (batch, bins, features), output (batch, channels)

    The axis is the price, not the time: the convolutions are symmetric, above and below the close are equal.
    The profile is only pooled by 3 (e.g. from 45 to 15 positions), so that the position of a plateau
    relative to the close is kept.
    """

    def __init__(self, in_channels: int, bins: int, channels: int = 32, pool: int = 3, dropout: float = 0.1):
        super().__init__()
        self.net = nn.Sequential(
            nn.Conv1d(in_channels, 16, 5, padding=2), nn.ReLU(),
            nn.Conv1d(16, channels, 5, padding=2), nn.ReLU(),
            nn.MaxPool1d(pool), nn.Flatten(), nn.Dropout(dropout),
            nn.Linear(channels * (bins // pool), channels), nn.ReLU())

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x.transpose(1, 2))


class PyramidTCN(nn.Module):
    """ the pattern recognition: short and long level, volume profile and scalar inputs -> one logit per class

    scalars: number of scalar inputs, passed to forward() after the profile; by default the two spans of the levels,
    more for further scalars such as the side of an entry. They go directly into the head.
    level_bins: optional volume profiles of the levels (Pyramid short_profile, long_profile), one profile branch
    for each, with its number of bins; they are passed to forward() after the scalars, in the same order.
    """

    def __init__(self, short_features: int = 12, long_features: int = 6, profile_features: int = 2, bins: int = 45,
                 channels: int = 32, hidden: int = 64, classes: int = 4, dropout: float = 0.1,
                 dilations: tuple[int, ...] = (1, 2, 4), level_bins: tuple[int, ...] = (), scalars: int = 2):
        super().__init__()
        self.short = SequenceBranch(short_features, channels, dilations, dropout=dropout)
        self.long = SequenceBranch(long_features, channels, dilations, dropout=dropout)
        self.profile = ProfileBranch(profile_features, bins, channels, dropout=dropout)
        self.levels = nn.ModuleList(ProfileBranch(profile_features, b, channels, dropout=dropout) for b in level_bins)
        self.head = nn.Sequential(
            nn.Linear((3 + len(level_bins)) * channels + scalars, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, classes))

    def forward(self, short: torch.Tensor, long: torch.Tensor, profile: torch.Tensor, scalars: torch.Tensor,
                *level_profiles: torch.Tensor) -> torch.Tensor:
        if len(level_profiles) != len(self.levels):
            raise ValueError(f"PyramidTCN: {len(self.levels)} level profiles expected, {len(level_profiles)} given")
        parts = [self.short(short), self.long(long), self.profile(profile)]
        parts += [branch(p) for branch, p in zip(self.levels, level_profiles)]
        return self.head(torch.cat(parts + [scalars], dim=1))


class FootprintNet(nn.Module):
    """ the footprint alone: volume profiles without scale (hour, short and long level) -> one logit per class

    No candles, no spans, no time of day: every input that shows the price movement teaches the network the ATR
    (N043). Each profile has its own profile branch, as in the PyramidTCN; the head is the same.
    profiles: number of volume profiles, passed to forward() in the order of the data set.
    """

    def __init__(self, profiles: int = 3, features: int = 2, bins: int = 31, channels: int = 32, hidden: int = 64,
                 classes: int = 3, dropout: float = 0.1):
        super().__init__()
        self.branches = nn.ModuleList(ProfileBranch(features, bins, channels, dropout=dropout) for _ in range(profiles))
        self.head = nn.Sequential(
            nn.Linear(profiles * channels, hidden), nn.ReLU(), nn.Dropout(dropout),
            nn.Linear(hidden, classes))

    def forward(self, *profiles: torch.Tensor) -> torch.Tensor:
        if len(profiles) != len(self.branches):
            raise ValueError(f"FootprintNet: {len(self.branches)} profiles expected, {len(profiles)} given")
        return self.head(torch.cat([branch(p) for branch, p in zip(self.branches, profiles)], dim=1))
