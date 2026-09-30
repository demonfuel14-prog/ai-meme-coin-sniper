from python.phase21_overnight_research import Row,fingerprint
def test_step13():
 r=[Row(0,1,True)]; assert fingerprint(r)==fingerprint(r) and len(fingerprint(r))==64