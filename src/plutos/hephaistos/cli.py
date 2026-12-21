#
# main cli for chart commands
#

import click
import logging

from . import core
from . import datasetcategory
from . import labeler
from . import pyramid

@click.group()
@click.option("--verbose", "-v", is_flag=True, help="aktivate log level DEBUG")
def hephaistos(verbose: bool):
    """ main command group for hephaistos """
    logging.basicConfig(level=logging.DEBUG if verbose else logging.INFO)


hephaistos.add_command(labeler.label_cmd)
hephaistos.add_command(core.prepare_cmd)
hephaistos.add_command(core.fit_cmd)
hephaistos.add_command(core.predict_cmd)
hephaistos.add_command(core.sim)
hephaistos.add_command(core.prec_recall)
hephaistos.add_command(datasetcategory.category)
hephaistos.add_command(pyramid.pyramid_cmd)

if __name__ == "__main__":
    hephaistos()
