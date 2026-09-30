from python.phase21_overnight_research import Row,evidence
def test_step11():
 r=[Row(i,2,True) for i in range(30)]; e=evidence({"name":"x","filters":{}},r,r); assert e["rank"][0]==e["validation"]["wilson_lower_95"]