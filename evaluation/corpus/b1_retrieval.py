"""Read-only B1 local route. No production engine, singleton encoders or translation clients."""
import enum
from b1 import *

def methods(file,env,classes=(),functions=(),constants=()):
    path=SERV/(file+'.py')
    tree=ast.parse(path.read_text(encoding='utf-8-sig'))
    keep=[]
    for node in tree.body:
        if isinstance(node,ast.ClassDef) and node.name in classes:
            node.body=[f for f in node.body if isinstance(f,ast.FunctionDef) and f.name in classes[node.name]]
            keep.append(node)
        if isinstance(node,ast.FunctionDef) and node.name in functions:keep.append(node)
        if isinstance(node,ast.Assign) and getattr(node.targets[0],'id',None) in constants:keep.append(node)
    exec(compile(ast.Module(body=keep,type_ignores=[]),str(path),'exec',
                 flags=__import__('__future__').annotations.compiler_flag),env)

def route(path,q,bge,mini,cfg,limit=10,**filters):
    validate_path(path)
    require(1<=limit<=50 and set(filters)<={'court','start','end','kind'},'filter')
    require(q.isascii() and q.strip(),'English pilot only')
    with closing(connect(path)) as db:
        docs=db.execute('select stable_id,indexing_status from legal_documents').fetchall()
        if not docs:return dict(status='empty',results=[])
        for doc in docs:
            inspect_doc(db,doc[0],cfg)
            if doc[1]!='completed':return dict(status='incomplete_index',results=[])
    import sqlalchemy as sa
    import numpy as np
    from sqlalchemy.orm import Session,load_only,registry
    from loguru import logger
    sys.path.insert(0,str(ROOT/'backend_fastapi'))
    try:
        from app.services import query_intelligence as qi
        from app.services.document_display_type import display_document_type
        from app.services.legal_document_presentation import clean_overview
    finally:sys.path.pop(0)
    class Category(enum.Enum):
        JUDGMENT='JUDGMENT'
    class Doc:pass
    class Chunk:pass
    engine=sa.create_engine('sqlite://',creator=lambda:connect(path))
    mapper=registry()
    try:
        mapper.map_imperatively(Doc,sa.Table('legal_documents',mapper.metadata,sa.Column('category',sa.Enum(Category)),autoload_with=engine))
        mapper.map_imperatively(Chunk,sa.Table('multilingual_index',mapper.metadata,autoload_with=engine))
        env=dict(vars(qi))
        env.update(np=np,json=json,re=re,hashlib=hashlib,math=math,logger=logger,load_only=load_only,
            LegalDocument=Doc,MultilingualIndex=Chunk,display_document_type=display_document_type,
            clean_overview=clean_overview,multilingual_embedding_service=bge,
            searchable_source=lambda:sa.and_(Doc.eligibility==YES,Doc.source=='dattam_supreme',
                Doc.indexing_status=='completed',Doc.uploaded_by.is_(None),Doc.external_id.is_(None),
                Doc.source_file.regexp_match(r'^open_supreme_[a-f0-9]{64}\.pdf$'),
                Doc.document_url.regexp_match(r'^https://indian-supreme-court-judgments\.s3\.ap-south-1\.amazonaws\.com/data/pdf/year=[0-9]{4}/[^?#]+\.pdf$')))
        methods('multilingual_indexing_service',env,{'MultilingualIndexingService':['is_indexed','needs_indexing']},
                ['_best_text','_chunk_text','_valid_vector','_decode','detect_language','_sha256'],
                ['CHUNK_SIZE','CHUNK_OVERLAP','_TAMIL_RANGE','_DEVANAGARI_RANGE','_SCRIPT_THRESHOLD'])
        env['bge_index']=env['MultilingualIndexingService']()
        methods('multilingual_search_service',env,{'MultilingualSearchService':['search','_resolve_query_language']},
            ['_parse_compatible_vector','_cosine_similarity','_clean_title','_extract_case_number','_resolve_source_url','_format_result'],
            ['DEFAULT_TOP_K','MAX_TOP_K','_SNIPPET_MAX_CHARS','SUPPORTED_QUERY_LANGUAGES','SUPPORTED_DOCUMENT_LANGUAGES'])
        env['multilingual_search_service']=env['MultilingualSearchService']()
        methods('semantic_search_service',env,{'SemanticSearchService':['retrieve','cosine_similarity']})
        env['local']=env['SemanticSearchService']()
        env['local'].embedding_service=mini
        methods('hybrid_search',env,functions=['retrieve','_matches','_sounds','title_alias','english_query','sufficient'],
                constants=['TERMS','_SOUND'])
        with Session(engine) as session:
            result=env['retrieve'](session,q,source='local',limit=limit,**filters)
            for item in result['results']:
                doc=session.get(Doc,item['id'])
                item['source_identity']=doc.stable_id
                item['provenance']=json.loads(doc.provenance)
                if item.get('matched_chunk_index') is not None:
                    chunk=session.query(Chunk).filter_by(document_id=doc.id,chunk_index=item['matched_chunk_index']).one()
                    item['spans']=json.loads(chunk.source_spans)
        return result
    finally:
        mapper.dispose()
        engine.dispose()

def smoke(path,q,pin,authorization,**filters):
    require(authorization==VARIANT+'-query','explicit query approval')
    validate_path(path)
    guard()
    conf=verify_inputs(pin,True)
    class Dense:
        model_name=MODEL
        expected_dim=1024
        def embed(self,text):
            guard(2)
            return self.embed_batch([text.strip()])[0].tolist()
        def embed_batch(self,texts):
            guard(2)
            return dense.encode([x[:8000] for x in texts],batch_size=4,normalize_embeddings=True,show_progress_bar=False)
    class Mini:
        def embed(self,text):
            guard(2)
            return small.encode(text).tolist()
    dense=load_encoder(conf,'bge',2)
    small=load_encoder(conf,'mini',2)
    return route(path,q,Dense(),Mini(),fingerprint(conf),**filters)
