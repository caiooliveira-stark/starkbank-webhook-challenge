from flask import Flask
from routes.webhookRoute import webhookRoute


def createApp(project):
    app = Flask(__name__)
    app.config["project"] = project
    app.register_blueprint(webhookRoute)
    return app
