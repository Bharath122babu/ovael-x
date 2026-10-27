"""No-network Linux OCR smoke corpus; does not certify arbitrary textbooks."""
from difflib import SequenceMatcher
from io import BytesIO
import json
import re
import argparse
from PIL import Image, ImageDraw, ImageFont
import pytesseract
from adaptive_backend.ocr import OCRService
from adaptive_backend.material_content import quality


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--long-scan',action='store_true');args=parser.parse_args()
    text = ('Plants use sunlight to make food.\n'
            'Chloroplasts contain green chlorophyll.\n'
            'Leaves absorb light and exchange gases.\n'
            'Water and carbon dioxide are inputs.\n'
            'Glucose stores useful chemical energy.\n'
            'Oxygen is released during this process.')
    page = Image.new('RGB', (1600, 950), 'white')
    ImageDraw.Draw(page).multiline_text((65, 90), text, font=ImageFont.load_default(size=52), fill='black', spacing=30)
    normalize=lambda s:re.sub(r'\s+', ' ', s).strip().casefold()
    reports=[]
    for label, image in [('clean_print', page), ('rotated_print', page.rotate(90,expand=True))]:
        data=BytesIO();image.save(data,format='PNG')
        result=OCRService().extract(data.getvalue(),language='auto')
        ratio=1.-SequenceMatcher(None,normalize(text),normalize(result.text)).ratio()
        reports.append({'case':label,'normalized_character_difference':round(ratio,4),'confidence':result.confidence,
            'quality':quality(result.text,method=result.engine,confidence=result.confidence)['quality'],'passed':ratio<=.02 and result.confidence>=.65})
    if args.long_scan:
        from dataclasses import replace
        from pathlib import Path
        from tempfile import TemporaryDirectory
        from fastapi.testclient import TestClient
        from adaptive_backend.app import create_app
        from adaptive_backend.config import Settings
        from adaptive_backend.worker import Worker
        scan=Image.new('RGB',(900,420),'white')
        ImageDraw.Draw(scan).multiline_text((35,40),'Photosynthesis uses sunlight.\nPlants absorb water and carbon dioxide.\nGlucose stores chemical energy.\nOxygen is released from green leaves.',font=ImageFont.load_default(size=30),fill='black',spacing=18)
        data=BytesIO();scan.save(data,format='PDF',save_all=True,append_images=[scan]*30,resolution=100.)
        with TemporaryDirectory(prefix='ocr-pipeline-') as directory:
            root=Path(directory)
            config=replace(Settings.from_env(),db_path=root/'test.db',database_url=None,storage_dir=root/'uploads',memory_dir=root/'memory',debug=True,
                production=False,background_documents=False,live_models_enabled=False,tutor_url=None,local_model_url=None,supervisor_url=None)
            app=create_app(config)
            with TestClient(app) as client:
                account=client.post('/v1/auth/register',json={'username':'ocr-pipeline','password':'Synthetic-only-2026!'}).json()
                headers={'Authorization':'Bearer '+account['access_token']}
                course=client.post('/v1/courses',headers=headers,json={'name':'OCR Biology','subject_id':'BIO','course_kind':'personal'}).json()
                response=client.post('/v1/documents/upload',headers=headers,params={'course_id':course['course_id']},files={'file':('31-page-scan.pdf',data.getvalue(),'application/pdf')})
                response.raise_for_status();initial=response.json()
                Worker(app.state.services).run_once()
                final=client.get('/v1/documents/'+initial['document_id'],headers=headers).json()
                passed=initial['pending_pages']==1 and final['status']=='ready' and final['usable_pages']==31
                reports.append({'case':'real_31_page_scan_and_worker_continuation','initial_usable':initial['usable_pages'],'initial_pending':initial['pending_pages'],
                    'final_usable':final['usable_pages'],'final_status':final['status'],'passed':passed})
    print(json.dumps({'network_calls':0,'installed_languages':pytesseract.get_languages(config=''), 'cases':reports,
        'scope':'Synthetic printed English only; Hindi recognition, handwriting, tables and equations are not certified by this smoke.'},indent=2))
    if not all(r['passed'] for r in reports):raise SystemExit(1)


if __name__=='__main__':main()
