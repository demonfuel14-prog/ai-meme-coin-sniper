from python.phase21_overnight_research import Row,evidence
def test_step9():
 assert not evidence({"name":"x","filters":{}},[Row(i,1,True) for i in range(30)],[Row(i,1,True) for i in range(10)])["eligible"]