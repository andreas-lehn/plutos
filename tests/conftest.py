# torch must be imported before xgboost: both bring their own OpenMP library (libomp),
# and with xgboost loaded first the first torch convolution crashes (segmentation fault, macOS).
import torch  # noqa: F401
