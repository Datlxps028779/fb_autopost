import os,json,urllib.request,hashlib,hmac,time,re
REPO='Datlxps028779/fb_autopost'
def api(path):
 req=urllib.request.Request('https://api.github.com/repos/'+REPO+'/'+path,headers={'Authorization':'Bearer '+os.environ['GH_TOKEN'],'User-Agent':'DatLe-release-sync','Accept':'application/vnd.github+json'})
 with urllib.request.urlopen(req,timeout=45) as response:return json.load(response)
def sync():
 releases=[]
 for page in range(1,101):
  batch=api('releases?per_page=100&page='+str(page));releases+=batch
  if len(batch)<100:break
 else:raise RuntimeError('Release inventory incomplete')
 rules={'autopost':r'^v\d+(?:\.\d+){1,2}$','autozalo':r'^autozalo-v\d+(?:\.\d+){1,2}$','radar':r'^autorada-v\d+(?:\.\d+){1,2}$'}
 for product,pattern in rules.items():
  candidates=[r for r in releases if not r['draft'] and not r['prerelease'] and re.fullmatch(pattern,r['tag_name'])]
  if not candidates:continue
  release=max(candidates,key=lambda r:(r['published_at'],r['id']));tag=release['tag_name'];version=re.sub(r'^(?:autozalo-|autorada-)?v','',tag)
  name='Setup.exe' if product=='autopost' else ('AutoZalo' if product=='autozalo' else 'AutoRada')+'-Setup-'+version+'.exe'
  assets=[a for a in release['assets'] if a['name']==name and a['state']=='uploaded' and a['size']>0]
  if len(assets)!=1:raise RuntimeError('Latest published installer missing: '+tag)
  asset=assets[0];base=os.environ['DOWNLOAD_SITE'].rstrip('/')
  try:
   with urllib.request.urlopen(urllib.request.Request(base+'/api/downloads/'+product,headers={'User-Agent':'Mozilla/5.0 DatLeReleaseSync/1.0'}),timeout=30) as response:current=json.load(response)
  except urllib.error.HTTPError as error:
   if error.code not in (404,503):raise
   current={}
  if current.get('release_id')==release['id'] and current.get('asset_id')==asset['id'] and current.get('asset_updated_at')==asset['updated_at']:print(product,tag,'already synchronized');continue
  expected_url='https://github.com/'+REPO+'/releases/download/'+tag+'/'+name
  if asset['browser_download_url']!=expected_url:raise RuntimeError('Unexpected download URL')
  digest=hashlib.sha256();size=0
  req=urllib.request.Request(expected_url,headers={'User-Agent':'DatLe-release-verification'})
  with urllib.request.urlopen(req,timeout=120) as response:
   while chunk:=response.read(1024*1024):
    size+=len(chunk);digest.update(chunk)
    if size>asset['size']:raise RuntimeError('Installer exceeds declared size')
  if size!=asset['size']:raise RuntimeError('Installer truncated')
  sha=digest.hexdigest()
  if asset.get('digest') and asset['digest']!='sha256:'+sha:raise RuntimeError('Installer digest mismatch')
  record={'product':product,'tag':tag,'release_id':release['id'],'asset_id':asset['id'],'asset_updated_at':asset['updated_at'],'published_at':release['published_at'],'name':name,'size':size,'sha256':sha,'url':expected_url}
  body=json.dumps(record,separators=(',',':')).encode();timestamp=str(int(time.time()));signature=hmac.new(os.environ['RELEASE_SYNC_SECRET'].encode(),timestamp.encode()+b'.'+body,hashlib.sha256).hexdigest()
  req=urllib.request.Request(base+'/api/release-sync',data=body,headers={'User-Agent':'Mozilla/5.0 DatLeReleaseSync/1.0','Content-Type':'application/json','X-Release-Time':timestamp,'X-Release-Signature':signature})
  with urllib.request.urlopen(req,timeout=45) as response:result=json.load(response)
  with urllib.request.urlopen(urllib.request.Request(base+'/api/downloads/'+product,headers={'User-Agent':'Mozilla/5.0 DatLeReleaseSync/1.0'}),timeout=30) as response:verified=json.load(response)
  if verified['release_id']!=release['id'] or verified['sha256']!=sha:raise RuntimeError('Destination did not update')
  print(product,tag,'verified bytes',size,'sha256',sha,'destination synchronized')
if __name__=='__main__':sync()
