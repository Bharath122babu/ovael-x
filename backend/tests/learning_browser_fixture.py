"""Disposable browser integration server; every model response is controlled."""
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json
import uvicorn
from conftest import settings as fixture_settings
from adaptive_backend.app import create_app


def main():
    with TemporaryDirectory(prefix='ovael-learning-browser-') as directory:
        config=replace(fixture_settings.__wrapped__(Path(directory)), memory_mode='server',
            tutor_url='http://fixture.invalid',tutor_model='controlled-fixture',live_models_enabled=True)
        app=create_app(config)
        captured=[]
        def chat(route,**kw):
            payload=json.loads(kw['user']);captured.append(payload)
            if 'second step' in str(payload.get('learner_message','')).casefold():
                return SimpleNamespace(text='The second step compares the observations using your selected source.')
            return SimpleNamespace(text='First step: observe the supplied material. Second step: compare observations.\n\nThis explanation uses the selected source.')
        def structured(route,**kw):
            p=kw['payload']
            if 'available_subjects' in p:
                return {'existing_subject_id':None,'subject_name':'Photosynthesis','focus_concept_name':'Photosynthesis','confidence':.9}
            if route=='planning':return {'subqueries':['photosynthesis']}
            if route=='validation':return {'accepted':True,'confidence':.95,'reason':'Controlled fixture validation'}
            return {'stem':'Which source term did we study?','answer_type':'free_text','answer_key':'photosynthesis','difficulty':.5}
        app.state.services.models.route_chat=chat
        app.state.services.models.route_json=structured
        @app.get('/fixture-stats')
        def stats():return {'payloads':captured}
        uvicorn.run(app,host='127.0.0.1',port=58816,access_log=False)


if __name__=='__main__':main()
