"""Close processed requests only after the new data branch is published.
Rejected conversations are also locked.
"""
import json
import sys
from .close_issue import finish_issue

def main():
    for result in json.load(open(sys.argv[1])):
        finish_issue(result["number"],result["message"],result["updatedAt"])

if __name__=="__main__":
    main()
