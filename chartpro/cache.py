"""Optional PostgreSQL derived-only cache. Publication fences remain authoritative.

Fixed slots bound physical logical occupancy (not PostgreSQL MVCC disk size).
No market archive, queue, or original event mutation. Cache is disposable.
"""
import hashlib,json
SLOTS=128
MAX_BYTES=1024*1024
VERSION=2

def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(',',':'),allow_nan=False)

def identity(series,lo,hi,minutes,sessions):
    raw=canonical([VERSION,series,lo,hi,minutes,sessions])
    key=hashlib.sha256(raw.encode()).hexdigest()
    return int(key[:8],16)%SLOTS,key

class AggregateCache:
    def __init__(self,repo):
        import psycopg
        self.repo=repo
        self.recoverable_errors=(psycopg.Error,)

    def check(self):
        with self.repo.connect() as c:
            row=c.execute("""SELECT to_regclass('moex482_chart.aggregate_cache'),
                has_schema_privilege(current_user,'moex482_chart','CREATE')""").fetchone()
            if not row[0] or row[1]:raise ValueError('Derived cache schema unavailable or unsafe')
            if not all(c.execute("""SELECT has_table_privilege(current_user,'moex482_chart.aggregate_cache','SELECT'),
                has_table_privilege(current_user,'moex482_chart.aggregate_cache','INSERT'),
                has_table_privilege(current_user,'moex482_chart.aggregate_cache','UPDATE'),
                NOT has_table_privilege(current_user,'moex482_chart.aggregate_cache','DELETE,TRUNCATE')""").fetchone()):
                raise ValueError('Derived cache permissions invalid')

    @staticmethod
    def range_revision(c,series,lo,hi,marker):
        # Independent of unrelated queue/provider publications; exact existing
        # range predicate, only reads the revision index (plan not yet verified).
        return c.execute("""SELECT coalesce(max(publication),0) FROM moex417.event
            WHERE namespace='bulk/bars' AND series=%s AND market_ms BETWEEN %s AND %s
            AND publication<=%s""",(series,lo,hi,marker)).fetchone()[0]

    def get(self,series,lo,hi,minutes,sessions,publication):
        slot,key=identity(series,lo,hi,minutes,sessions)
        with self.repo.connect() as c:
            c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
            c.execute("SET LOCAL statement_timeout='1500ms'")
            marker=self.repo.check_marker(c,publication)
            revision=self.range_revision(c,series,lo,hi,marker)
            row=c.execute("""SELECT body,checksum FROM moex482_chart.aggregate_cache
                WHERE slot=%s AND cache_key=%s AND publication=%s""",(slot,key,revision)).fetchone()
        if row:
            raw,checksum=row
            if len(raw.encode())<=MAX_BYTES and hashlib.sha256(raw.encode()).hexdigest()==checksum:
                try:value=json.loads(raw)
                except (ValueError,TypeError):return marker,None
                if isinstance(value,dict) and value.get('series')==series and value.get('minutes')==minutes:
                    return marker,{**value,'publication':marker}
        return marker,None

    def put(self,series,lo,hi,minutes,sessions,result):
        # The downloader disk reserve applies to optional derived writes too.
        disk=getattr(getattr(self.repo,'background',None),'disk',None)
        if disk is not None and disk.status()['state'] in ('low','unavailable'):return False
        slot,key=identity(series,lo,hi,minutes,sessions)
        raw=canonical(result)
        if len(raw.encode())>MAX_BYTES:return False
        digest=hashlib.sha256(raw.encode()).hexdigest()
        with self.repo.connect() as c:
            c.execute("SET LOCAL lock_timeout='300ms'")
            c.execute("SET LOCAL statement_timeout='1500ms'")
            revision=self.range_revision(c,series,lo,hi,result['publication'])
            c.execute("""INSERT INTO moex482_chart.aggregate_cache AS old
                (slot,cache_key,publication,body,checksum) VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT (slot) DO UPDATE SET cache_key=excluded.cache_key,
                publication=excluded.publication,body=excluded.body,checksum=excluded.checksum
                WHERE old.cache_key<>excluded.cache_key OR old.publication<=excluded.publication""",(slot,key,revision,raw,digest))
        return True

    def get_tiles(self,keys):
        """Batch fetch; precise key and source revision checked after slot lookup."""
        if not keys:return {}
        expected={(slot,key,rev) for slot,key,rev in keys}
        with self.repo.connect() as c:
            c.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY')
            c.execute("SET LOCAL statement_timeout='1500ms'")
            rows=c.execute("""SELECT slot,cache_key,publication,body,checksum FROM moex482_chart.aggregate_cache
                WHERE slot=ANY(%s::smallint[])""",(sorted({k[0] for k in keys}),)).fetchall()
        out={}
        for slot,key,rev,body,checksum in rows:
            if (slot,key,rev) not in expected or len(body.encode())>MAX_BYTES or hashlib.sha256(body.encode()).hexdigest()!=checksum:continue
            try:
                value=json.loads(body)
                if isinstance(value,dict):out[key,rev]=value
            except (ValueError,TypeError):continue
        return out

    def put_tiles(self,values):
        disk=getattr(getattr(self.repo,'background',None),'disk',None)
        if disk is not None and disk.status()['state'] in ('low','unavailable'):return False
        by_slot={}
        for slot,key,rev,value in values:
            body=canonical(value)
            if len(body.encode())>MAX_BYTES:continue
            row=dict(slot=slot,cache_key=key,publication=rev,body=body,checksum=hashlib.sha256(body.encode()).hexdigest())
            if slot not in by_slot or by_slot[slot]['cache_key']!=key or by_slot[slot]['publication']<=rev:by_slot[slot]=row
        if not by_slot:return False
        with self.repo.connect() as c:
            c.execute("SET LOCAL lock_timeout='300ms'")
            c.execute("SET LOCAL statement_timeout='1500ms'")
            c.execute("""INSERT INTO moex482_chart.aggregate_cache AS old(slot,cache_key,publication,body,checksum)
                SELECT slot,cache_key,publication,body,checksum FROM jsonb_to_recordset(%s::jsonb)
                AS q(slot smallint,cache_key text,publication bigint,body text,checksum text)
                ORDER BY slot
                ON CONFLICT(slot) DO UPDATE SET cache_key=excluded.cache_key,
                publication=excluded.publication,body=excluded.body,checksum=excluded.checksum
                WHERE old.cache_key<>excluded.cache_key OR old.publication<=excluded.publication""",(canonical(list(by_slot.values())),))
        return True
