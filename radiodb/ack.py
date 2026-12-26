"""Close processed requests only after the new data branch is published."""
import json
import subprocess
import sys
for result in json.load(open(sys.argv[1])):
    n=str(int(result["number"]))
    current=json.loads(subprocess.check_output(["gh","issue","view",n,"--json","updatedAt,state"],text=True))
    if current["state"]!="OPEN" or current["updatedAt"]!=result["updatedAt"]: continue
    subprocess.run(["gh","issue","close",n,"--comment",result["message"]],check=True)
