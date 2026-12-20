from nextstep.models import UserRequest
from nextstep.agent.harness import AgentHarness
def main():
    print("NEXT STEP — mode démo. Tape quit pour sortir.")
    while True:
        msg=input("\nVotre demande > ").strip()
        if msg.lower() in {"quit","exit"}: break
        if len(msg)<2: continue
        r=AgentHarness().run(UserRequest(message=msg))
        print("\n"+r.answer)
        for s in r.sources: print("-",s.title,s.url)
        print("[skill="+r.skill+"; trace="+r.trace_id+"]")
if __name__=="__main__": main()
