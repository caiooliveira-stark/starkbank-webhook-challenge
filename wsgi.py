from logging import INFO, basicConfig
from app import createApp
from gateways.starkGateway import loadProject

basicConfig(level=INFO)
app = createApp(project=loadProject())
