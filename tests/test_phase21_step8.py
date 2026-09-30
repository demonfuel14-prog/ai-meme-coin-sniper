from python.phase21_overnight_research import Row,candidates
def test_step8():
 assert len(candidates([Row(i,1,True,10000+i*1000,60+i) for i in range(10)]))>1