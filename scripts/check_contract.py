"""Check the real case's original output contract. Never invent a completion result."""
import argparse
from pathlib import Path
import sys
from common import read_json, dump


def check(case_path,result_path):
    case=read_json(case_path); result=read_json(result_path); errors=[]; contract=case.get("output_contract")
    completed=result.get('status') in ('success','complete','completed','ok')
    if result.get("case_id")!=case.get("case_id"): errors.append("case_id must match actual input")
    def fields(template,actual,path="result"):
        if isinstance(template,list):
            for key in template:
                if not isinstance(key,str):continue
                if not isinstance(actual,dict) or key not in actual: errors.append(path+" missing field "+key)
                elif completed and actual[key] is None:errors.append(path+" completed result has null required field: "+key)
        elif isinstance(template,dict):
            if template.get("type")=="object" or "properties" in template:
                try:
                    import jsonschema
                    jsonschema.validate(actual,template)
                except ImportError: errors.append("JSON Schema contract: jsonschema required for full validation")
                except Exception as exc: errors.append(path+": "+str(exc))
            else:
                for key,value in template.items():
                    if not isinstance(actual,dict) or key not in actual: errors.append(path+" missing field "+key)
                    elif isinstance(value,(dict,list)): fields(value,actual[key],path+"."+key)
    if contract is None: errors.append("No output_contract found; read task.md for exact requirements")
    else: fields(contract,result)
    return {"contract_fields_pass":not errors,"errors":errors,"note":"Field/schema check only. Open all referenced artifacts, read checks, and assess scientific content and honest status separately."}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("case");p.add_argument("result");p.add_argument("--report")
    a=p.parse_args();r=check(a.case,a.result)
    if a.report: dump(a.report,r)
    print(r);sys.exit(0 if r["contract_fields_pass"] else 2)
