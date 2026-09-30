from python.phase21_overnight_research import Row,split
def test_step6():
 d,v,h=split([Row(i,1,True) for i in range(100)]); assert (len(d),len(v),len(h))==(60,20,20)