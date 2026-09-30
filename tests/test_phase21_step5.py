from python.phase21_overnight_research import Row,completeness
def test_step5():
 assert completeness([Row(0,1,True,1),Row(1,-1,False)])["liquidity"]==50