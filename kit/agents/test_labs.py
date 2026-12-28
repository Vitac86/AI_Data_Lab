import unittest,threading
from urllib.error import HTTPError
import rooms,workflow,audit,review

class Checks(unittest.TestCase):
    def test_api(self):
        with rooms.HTTPServer(("127.0.0.1",0), rooms.Service) as s:
            threading.Thread(target=s.serve_forever,daemon=True).start()
            try:
                url=f'http://127.0.0.1:{s.server_port}/rooms'
                self.assertEqual(rooms.post(url,{"people":12,"screen":True})["rooms"][0]["rub"],850)
                with self.assertRaises(HTTPError) as err:
                    rooms.post(url,{"people":True,"screen":0})
                self.assertEqual(err.exception.code,400)
            finally:
                s.shutdown()
    def test_tools(self):
        fn={"name":"find_rooms","arguments":{"people":12,"screen":True}}
        def fake(url,p):
            if len(p['messages'])==2:
                return {"done":True,"message":{"role":"assistant","content":"","tool_calls":[{"function":fn}]}}
            self.assertIn("Ива",p['messages'][-1]["content"])
            return {"done":True,"message":{"role":"assistant","content":"Ива"}}
        self.assertEqual(rooms.agent("fake",ask=fake),"Ива")
        with self.assertRaises(ValueError):
            rooms.dispatch({"name":"book"})
        self.assertEqual(rooms.search(dict(people=25,screen=True)),[])
    def test_flow(self):
        self.assertEqual(workflow.run(trace=False)["суммы"],(72,240))
        for mode in ("raw","cycle"):
            with self.assertRaises(ValueError):
                workflow.run(mode,False)
    def test_quality(self):
        self.assertEqual([audit.score(v)["loss"] for v in audit.SAMPLES.values()],[15,2])
        self.assertIsNone(audit.score([None]*12)["risk"])
        self.assertEqual(audit.score(audit.KEY)["loss"],0)

    def test_strict_call(self):
        for raw in ('{"people":5,"people":12,"screen":true}', '{"people":NaN}'):
            with self.assertRaises(ValueError):
                rooms.strict_json(raw)
        for value in (True,12.0,0,101,"12"):
            with self.assertRaises(ValueError):
                rooms.search(dict(people=value,screen=True))
        self.assertEqual(rooms.search(dict(people=12,screen=False))[0]["rub"],600)
        self.assertEqual(rooms.search(dict(people=13,screen=True))[0]["rub"],1350)
        with self.assertRaises(ValueError):
            rooms.agent("fake",ask=lambda *a:{"done":True,"done_reason":"length"})
    def test_duplicate_revision(self):
        rows=workflow.load()
        for seq in [rows+[rows[2]],list(reversed(rows+[rows[2]]))]:
            with self.assertRaises(ValueError):
                workflow.clean(seq)
    def test_bad_control(self):
        rows=workflow.clean(workflow.load())
        rows[0]["calls"]-=1
        rows[1]["calls"]+=1
        with self.assertRaises(ValueError):
            workflow.verify(workflow.metrics(rows),rows)
    def test_blind(self):
        def fake(url,p):
            self.assertEqual(len(p["messages"]),1)
            return {"done":True,"message":{"content":'{"calls":72,"minutes":240}'}}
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
