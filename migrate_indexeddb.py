"""Read the exported .moexbackup, preview, then explicitly apply the exact SHA."""
from tools.common import *
from stream418 import Stage
from repository456 import PolicyRepository
import argparse,re
def main():
    p=argparse.ArgumentParser();p.add_argument('file');p.add_argument('--inspect-only',action='store_true');p.add_argument('--apply-sha256');p.add_argument('--stage-dir');a=p.parse_args()
    need(not(a.inspect_only and a.apply_sha256),'Cannot apply in inspect mode')
    if a.apply_sha256:
        need(re.fullmatch('[a-f0-9]{64}',a.apply_sha256),'Invalid SHA')
        need(input('Type IMPORT '+DB+': ')=='IMPORT '+DB,'Cancelled')
    with Stage(a.stage_dir) as stage:
        report=stage.load(a.file)
        if a.inspect_only:show({**report,'committed':False,'databaseChecked':False});return
        repo=PolicyRepository(dsn(RUNTIME,password('moex416_runtime password')))
        health_ok(repo.health())
        show(stage.publish(repo,preview=not a.apply_sha256,expected=a.apply_sha256))
if __name__=='__main__':run(main)
