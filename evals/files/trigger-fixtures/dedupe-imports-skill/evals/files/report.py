import os
import os
from datetime import date
from datetime import timedelta


def week_ago():
    return date.today() - timedelta(days=7)


def home():
    return os.environ.get("HOME")
