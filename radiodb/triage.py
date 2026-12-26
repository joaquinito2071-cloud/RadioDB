"""Close and lock malformed or off-topic issues without touching catalogue data/secrets."""
import json
import os
from .moderation import classify
from .close_issue import finish_issue

def main():
    event=json.load(open(os.environ["GITHUB_EVENT_PATH"]))
    issue=event["issue"]
    kind,request,error=classify(issue)
    if error:
        finish_issue(issue["number"],error,issue["updated_at"])
    else:
        print("Valid issue form. Awaiting catalogue processing.")

if __name__=="__main__":
    main()
