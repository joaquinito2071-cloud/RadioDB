"""Close malformed or off-topic issues without touching catalogue data/secrets."""
import json
import os
import subprocess
from .moderation import classify
event=json.load(open(os.environ["GITHUB_EVENT_PATH"]))
issue=event["issue"]
kind,request,error=classify(issue)
if error:
    n=str(int(issue["number"]))
    # Avoid closing an issue that has changed since the triggering event.
    current=json.loads(subprocess.check_output(["gh","issue","view",n,"--json","updatedAt,state"],text=True))
    if current["state"]=="OPEN" and current["updatedAt"]==issue["updated_at"]:
        subprocess.run(["gh","issue","close",n,"--comment",error],check=True)
else:
    print("Valid issue form. Awaiting catalogue processing.")
