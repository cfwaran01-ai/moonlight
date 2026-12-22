"""Run on the owner's PC using Python 3.10+ and a signed-in Railway CLI."""
import base64
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import urlencode, parse_qs, urlsplit
from urllib.request import Request, urlopen
from urllib.error import HTTPError

PROJECT = 'f20bdaef-21a5-44f4-918d-e3c66f94e4cc'
SERVICE = '67ebbcf1-7d88-4050-88cd-edbf3fc00cc2'
ENV = '5e18514f-c8a2-495b-b61b-a09c59730224'
SCOPE = 'https://www.googleapis.com/auth/drive.file'
API = 'https://www.googleapis.com/drive/v3/files'
FOLDER = 'application/vnd.google-apps.folder'


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def authorize(client):
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip('=')
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            url = urlsplit(self.path)
            args = parse_qs(url.query)
            if url.path != '/' or args.get('state') != [state]:
                self.send_error(400)
                return
            result.update(args)
            self.send_response(200)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('Referrer-Policy', 'no-referrer')
            self.end_headers()
            self.wfile.write(b'Return to the setup window to check the result.')

    with HTTPServer(('127.0.0.1', 0), Callback) as server:
        redirect = 'http://127.0.0.1:%s/' % server.server_port
        query = dict(client_id=client['client_id'], redirect_uri=redirect, scope=SCOPE,
                     response_type='code', access_type='offline', prompt='consent',
                     state=state, code_challenge=challenge, code_challenge_method='S256')
        print('Approve access in your browser using the Google account that owns the backup client.')
        require(webbrowser.open('https://accounts.google.com/o/oauth2/v2/auth?'+urlencode(query)),
                'Could not open the browser.')
        server.timeout = 1
        deadline = time.monotonic()+300
        while not result and time.monotonic()<deadline:
            server.handle_request()
    require(result.get('code'), 'Sign-in cancelled or timed out.')
    body = dict(client_id=client['client_id'], client_secret=client['client_secret'],
                grant_type='authorization_code', redirect_uri=redirect,
                code=result['code'][0], code_verifier=verifier)
    with urlopen('https://oauth2.googleapis.com/token', urlencode(body).encode(), timeout=45) as r:
        tokens = json.load(r)
    require(tokens.get('refresh_token') and tokens.get('scope','').split()==[SCOPE],
            'Missing offline access or unexpected permissions. No Railway update.')
    return tokens


def folder(token, parent, role, name):
    headers = {'Authorization':'Bearer '+token, 'Content-Type':'application/json'}
    fields = 'id,shared,ownedByMe,mimeType'
    query = "'%s' in parents and trashed=false and appProperties has { key='mlFolder' and value='%s' }" % (parent,role)
    url = API+'?'+urlencode(dict(q=query, fields='nextPageToken,incompleteSearch,files('+fields+')'))
    with urlopen(Request(url,headers=headers),timeout=45) as r:
        page = json.load(r)
    rows = page['files']
    require(len(rows)<=1 and not page.get('nextPageToken') and not page.get('incompleteSearch'),
            'Ambiguous Drive folder. Setup stopped.')
    if rows:
        f = rows[0]
    else:
        data = dict(name=name, mimeType=FOLDER, parents=[parent],appProperties={'mlFolder':role})
        with urlopen(Request(API+'?fields='+fields,json.dumps(data).encode(),headers),timeout=45) as r:
            f = json.load(r)
    require(f.get('ownedByMe') and f.get('shared') is False and f['mimeType']==FOLDER,
            'Please use a private Drive folder.')
    return f['id']


def main():
    from tkinter import Tk, filedialog
    cli = shutil.which('railway') or shutil.which('railway.cmd')
    require(cli,'Install the Railway CLI on this PC and run railway login first.')
    Tk().withdraw()
    path = filedialog.askopenfilename(title='Choose the NEW Personal Mode JSON',filetypes=[('OAuth JSON','*.json')])
    require(path,'Cancelled.')
    client = json.loads(Path(path).read_text(encoding='utf-8-sig'))['installed']
    project = client['project_id']
    require(re.fullmatch('[a-z][a-z0-9-]{4,29}',project) and project!='stone-flux-378010',
            'Choose the replacement Personal Mode Desktop credentials.')
    print('Google project:',project)
    print('Check Google Drive API in this project. Enable it if necessary.')
    webbrowser.open('https://console.cloud.google.com/apis/library/drive.googleapis.com?project='+project)
    input('When the API is enabled, press Enter here. ')
    with tempfile.TemporaryDirectory() as work:
        def railway(*args, data=None):
            subprocess.run([cli,*args],cwd=work,input=data,check=True,timeout=90,
                           stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        railway('link','--project',PROJECT,'--environment',ENV,'--service',SERVICE,'--json')
        tokens = authorize(client)
        token = tokens['access_token']
        root = folder(token,'root','moonlight-staging-v1','Moonlight ERP Scheduled Backups')
        config = dict(client_id=client['client_id'], client_secret=client['client_secret'],
                      refresh_token=tokens['refresh_token'],
                      automatic=folder(token,root,'auto','Automatic'),
                      masters=folder(token,root,'monthly','Monthly Masters'))
        print('Private backup folders ready. Only this app’s files are authorized.')
        require(input('Save Google credentials in Railway moonlight-restore / staging? Type YES: ')=='YES',
                'Railway unchanged.')
        railway('variable','set','ML_DRIVE_OAUTH','--stdin','--skip-deploys',
                '--service',SERVICE,'--environment',ENV,data=json.dumps(config).encode())
        print('Saved. Deployment and first backup verification are still required.')


if __name__=='__main__':
    try:
        main()
    except HTTPError as err:
        print('Google returned HTTP',err.code,'Check the Drive API and account. No credentials printed.')
        raise SystemExit(1)
    except subprocess.SubprocessError:
        raise SystemExit('Railway command failed. Check railway whoami and your project access.')
    except Exception as err:
        raise SystemExit('Setup stopped: '+type(err).__name__+'. Keep credentials private.')
