"""Close a processed issue and lock rejected conversations."""
import json
import subprocess
import time

def lock_issue(number):
    """Retry transient lock failures; never silently treat an unlocked issue as done."""
    command=["gh","issue","lock",str(int(number)),"--reason","resolved"]
    for attempt in range(3):
        try:
            subprocess.run(command,check=True)
            return
        except subprocess.CalledProcessError:
            if attempt==2:
                raise
            time.sleep(2**attempt)

def finish_issue(number,message,expected_updated_at):
    """Do not close stale requests or lock accepted ones."""
    n=str(int(number))
    current=json.loads(subprocess.check_output(["gh","issue","view",n,"--json","updatedAt,state"],text=True))
    if current["state"]!="OPEN" or current["updatedAt"]!=expected_updated_at:
        return False
    rejected=message.startswith("Rejected:")
    reason="not planned" if rejected else "completed"
    subprocess.run(["gh","issue","close",n,"--reason",reason,"--comment",message],check=True)
    if rejected:
        lock_issue(n)
    return True
