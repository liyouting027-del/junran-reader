"""Manual check with a fresh, isolated dummy credential, removed in finally."""
import sys,uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import credentials
def check():
    opts=dict(service='custom',url='https://'+uuid.uuid4().hex+'.invalid/v1',key='test-'+uuid.uuid4().hex)
    assert not credentials.manage('status',opts)['saved']
    created=False
    try:
        credentials.manage('save',opts)
        created=True
        assert credentials.manage('status',opts)['saved']
        assert credentials.resolve(opts)==opts['key']
        opts['key']='replacement-'+uuid.uuid4().hex
        credentials.manage('save',opts)
        assert credentials.resolve(opts)==opts['key']
    finally:
        if created:credentials.manage('delete',opts)
    assert not credentials.manage('status',opts)['saved']
    print('Native save/load/replace/delete passed.')
if __name__=='__main__':check()
