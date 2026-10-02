from python.foundry_walk_forward_validation import build_walk_forward_folds,validate_no_walk_forward_leakage

def test_walk_forward_only_trains_on_past():
    rows=[{'timestamp':f'2026-01-0{i}','opportunity_id':f'o{i}'} for i in range(1,7)]; f=build_walk_forward_folds(rows,min_train=3,validation_size=1); assert len(f)==3 and validate_no_walk_forward_leakage(f)
