import os,tempfile,unittest,io
from pathlib import Path
from PIL import Image
from werkzeug.security import generate_password_hash
tmp=tempfile.TemporaryDirectory()
os.environ.update(DB_PATH=str(Path(tmp.name)/'test.db'),SECRET_KEY='test-only',ADMIN_PASSWORD_HASH=generate_password_hash('test-only'),HTTPS='0')
import app as mod
class Smoke(unittest.TestCase):
 def setUp(self):
  self.c=mod.app.test_client()
  mod.app.config['TESTING']=True
 def csrf(self):
  with self.c.session_transaction() as sess:
   sess['csrf']='test-token'
  return 'test-token'
 def test_public_pages(self):
  for url in ('/','/presentation','/faq','/privacy','/village','/avent','/sapin','/traineau','/livre','/jeux','/atelier','/rennes','/boule','/passeport','/photomaton','/api/tree','/admin'):
   with self.subTest(url=url):self.assertEqual(self.c.get(url).status_code,200)
  for lang in mod.T:
   self.assertEqual(self.c.get('/?lang='+lang).status_code,200)
 def test_homepage_artwork(self):
  response=self.c.get('/')
  self.assertIn(b'/illustration',response.data)
  response=self.c.get('/illustration')
  self.assertEqual(response.status_code,200)
  with Image.open(io.BytesIO(response.data)) as im:
   self.assertGreater(im.width,500)
   im.verify()
 def test_letter_flow(self):
  csrf=self.csrf()
  data={'name':'Test fictif','email':'parent@example.invalid','body':'Lettre de test','lang':'en','consent':'1','parent_confirm':'1','csrf':csrf}
  self.assertEqual(self.c.post('/',data={**data,'parent_confirm':''}).status_code,400)
  img=io.BytesIO();Image.new('RGB',(16,16),'red').save(img,'PNG');img.seek(0)
  response=self.c.post('/',data={**data,'photo_consent':'1','photo':(img,'test.png')})
  self.assertEqual(response.status_code,200)
  with mod.db() as conn:r=conn.execute('SELECT * FROM letters WHERE email=?',(data['email'],)).fetchone()
  self.assertTrue(r['photo']);code=r['id']
  self.assertEqual(self.c.get('/admin/photo/'+code).status_code,403)
  self.assertEqual(self.c.get('/admin/gift/'+code+'/elf').status_code,403)
  self.assertEqual(self.c.get('/cadeaux').status_code,403)
  self.assertEqual(self.c.post('/track',data={'csrf':csrf,'code':code}).status_code,200)
  self.assertEqual(self.c.post('/admin',data={'csrf':csrf,'password':'test-only'}).status_code,302)
  csrf=self.csrf()
  for url in ('/admin','/admin/settings','/admin/livre','/admin/statistiques','/admin/illustration'):
   self.assertEqual(self.c.get(url).status_code,200)
  self.assertEqual(self.c.post('/admin/letter/'+code,data={'csrf':csrf,'action':'draft'}).status_code,302)
  with mod.db() as conn:r=conn.execute('SELECT * FROM letters WHERE id=?',(code,)).fetchone()
  self.assertIn('Dear Test fictif',r['reply'])
  for kind in ('elf','certificate'):
   res=self.c.get('/admin/gift/'+code+'/'+kind)
   self.assertEqual(res.status_code,200)
   self.assertTrue(res.data.startswith(b'%PDF'))
  self.c.post('/admin/letter/'+code,data={'csrf':csrf,'action':'ready','reply':'Merry Christmas!'})
  self.assertEqual(self.c.get('/cadeaux').status_code,403)
  with mod.db() as conn:conn.execute("UPDATE settings SET v='2000-01-01T00:00' WHERE k='delivery'")
  self.assertEqual(self.c.post('/track',data={'csrf':csrf,'code':code}).status_code,200)
  self.assertEqual(self.c.get('/cadeaux').status_code,200)
  self.assertTrue(self.c.get('/cadeaux/certificate').data.startswith(b'%PDF'))
  self.c.post('/admin/letter/'+code,data={'csrf':csrf,'action':'delete'})
  self.assertEqual(self.c.get('/cadeaux').status_code,403)
if __name__=='__main__':unittest.main(verbosity=2)
