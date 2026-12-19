""" run an analysis script with config overrides: run_with.py KEY=VALUE ... SCRIPT ARGS... """
import sys, runpy
from plutos.hephaistos import config
from plutos.kairos import config as kairos_config
args = sys.argv[1:]
while '=' in args[0]:
    key, value = args.pop(0).split('=')
    module = kairos_config if hasattr(kairos_config, key) else config
    setattr(module, key, type(getattr(module, key))(float(value)))
sys.argv = args
runpy.run_path(args[0], run_name='__main__')
