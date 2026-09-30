import pytest
from python.production_singleton import ProductionSingletonGuard, ProductionSingletonError

def test_singleton_blocks_second_owner_and_releases(tmp_path):
    path=tmp_path/'runtime.lock'; a=ProductionSingletonGuard(path).acquire()
    try:
        with pytest.raises(ProductionSingletonError): ProductionSingletonGuard(path).acquire()
    finally: a.release()
    b=ProductionSingletonGuard(path).acquire(); b.release()