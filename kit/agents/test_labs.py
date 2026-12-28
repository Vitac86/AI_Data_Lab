import unittest,threading
from urllib.error import HTTPError
import plans,workflow,audit,review

class Checks(unittest.TestCase):
    def test_api(self):
        with plans.HTTPServer(("127.0.0.1",0), plans.Service) as s:
            threading.Thread(target=s.serve_forever,daemon=True).start()
            try:
                url=f'http://127.0.0.1:{s.server_port}/plans'
                self.assertEqual(plans.post(url,{"trades":12,"csv":True})["plans"][0]["rub"],850)
                with self.assertRaises(HTTPError) as err:
                    plans.post(url,{"trades":True,"csv":0})
                self.assertEqual(err.exception.code,400)
            finally:
                s.shutdown()
    def test_tools(self):
        fn={"name":"find_plans","arguments":{"trades":12,"csv":True}}
        def fake(url,p):
            if len(p['messages'])==2:
                return {"done":True,"message":{"role":"assistant","content":"","tool_calls":[{"function":fn}]}}
            self.assertIn("Ива",p['messages'][-1]["content"])
            return {"done":True,"message":{"role":"assistant","content":"Ива"}}
        self.assertEqual(plans.agent("fake",ask=fake),"Ива")
        with self.assertRaises(ValueError):
            plans.dispatch({"name":"activate_plan"})
        self.assertEqual(plans.search(dict(trades=25,csv=True)),[])
        for required in (False, True):
            previous=None
            for n in range(1,26):
                found=plans.search(dict(trades=n,csv=required))
                names={row["plan"] for row in found}
                if previous is not None:
                    self.assertLessEqual(names,previous)
                self.assertEqual(bool(found),n<=24)
                previous=names
    def test_flow(self):
        report=workflow.run(trace=False)
        self.assertEqual(report["суммы"],(72,240))
        self.assertEqual(len(report["отбор"]),7)
        self.assertEqual([(r["symbol"],r["minutes"]) for r in report["отбор"] if r["trades"]==0],[("B",10)])
        last={**report["отбор"][0],"revision":9,"status":"invalid"}
        self.assertEqual(workflow.clean([last,report["отбор"][0]]),[])
        for mode in ("raw","cycle"):
            with self.assertRaises(ValueError):
                workflow.run(mode,False)
    def test_quality(self):
        import json
        from pathlib import Path
        questions=json.loads(Path(__file__).with_name("questions.json").read_text(encoding="utf-8"))
        self.assertEqual(list(questions["questions"]),[f"{i:02}" for i in range(1,len(audit.KEY)+1)])
        self.assertEqual([audit.score(v)["loss"] for v in audit.SAMPLES.values()],[15,2])
        self.assertIsNone(audit.score([None]*12)["risk"])
        self.assertEqual(audit.score(audit.KEY)["loss"],0)

    def test_strict_call(self):
        for raw in ('{"trades":5,"trades":12,"csv":true}', '{"trades":NaN}'):
            with self.assertRaises(ValueError):
                plans.strict_json(raw)
        for value in (True,12.0,0,101,"12"):
            with self.assertRaises(ValueError):
                plans.search(dict(trades=value,csv=True))
        self.assertEqual(plans.search(dict(trades=12,csv=False))[0]["rub"],600)
        self.assertEqual(plans.search(dict(trades=13,csv=True))[0]["rub"],1350)
        with self.assertRaises(ValueError):
            plans.agent("fake",ask=lambda *a:{"done":True,"done_reason":"length"})
    def test_duplicate_revision(self):
        rows=workflow.load()
        for seq in [rows+[rows[2]],list(reversed(rows+[rows[2]]))]:
            with self.assertRaises(ValueError):
                workflow.clean(seq)
    def test_bad_control(self):
        rows=workflow.clean(workflow.load())
        rows[0]["trades"]-=1
        rows[1]["trades"]+=1
        with self.assertRaises(ValueError):
            workflow.verify(workflow.metrics(rows),rows)
    def test_blind(self):
        def fake(url,p):
            self.assertEqual(len(p["messages"]),1)
            return {"done":True,"message":{"content":'{"trades":72,"minutes":240}'}}
        rows=list(review.run(["revision-1","clean-1"],17,"fake",fake))
        self.assertTrue(all(r["exact"] and r["decision_ok"] for r in rows))
        self.assertTrue(all("Черновик" not in r["prompt"] for r in rows if r["arm"]=="blind"))
        self.assertTrue(all("failure" in r for r in review.run(["clean-1"],1,"fake",lambda *a: {})))
        demo=list(review.run(review.CANDIDATES,17))
        self.assertEqual(sum(r["exact"] for r in demo),14)
    def test_cost(self):
        self.assertEqual(audit.score(audit.SAMPLES["A"],.5)["loss"],1.5)
        for value in (-1,float("nan"),float("inf")):
            with self.assertRaises(ValueError):
                audit.score(audit.KEY,value)
        with self.assertRaises(ValueError):
            audit.score(["девяносто"]+audit.KEY[1:])
        self.assertEqual(audit.score(audit.KEY)["by_id"]["10"],"refuse_ok")

if __name__=="__main__":
    unittest.main()
