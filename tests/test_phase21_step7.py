from python.phase21_overnight_research import Row,stats
def test_step7():
 s=stats([Row(0,10,True),Row(1,-5,False),Row(2,10,True)]); assert s.win_rate>50 and s.expectancy>0 and s.profit_factor==4 and s.max_drawdown==5