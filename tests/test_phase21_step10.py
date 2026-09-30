from python.phase21_overnight_research import Row,evidence
def test_step10():
 d=[Row(i,1,True) for i in range(40)]; v=[Row(i,1,True) if i<13 else Row(i,-1,False) for i in range(30)]; assert not evidence({"name":"x","filters":{}},d,v)["eligible"]