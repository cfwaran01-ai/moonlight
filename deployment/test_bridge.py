import os
import unittest
from unittest.mock import patch, MagicMock
import menu_bridge as bridge


class PrivateBridge(unittest.TestCase):
    @patch.dict(os.environ, dict(ML_MENU_ORIGIN=bridge.ORIGIN, ML_PRIVATE_STAGING_SYNC='yes',
                               PGHOST='restore-db.railway.internal', ML_MENU_TOKEN='t'*64))
    def test_scope(self):
        bridge.validate('moonlight_restore')
        with self.assertRaises(RuntimeError):
            bridge.validate('production')
        for key in ['ML_MENU_ORIGIN','ML_MENU_TOKEN','PGHOST','ML_PRIVATE_STAGING_SYNC']:
            with patch.dict(os.environ, {key:'wrong'}), self.assertRaises(RuntimeError):
                bridge.validate('moonlight_restore')

    @patch.object(bridge,'validate')
    def test_existing_register_and_no_implicit_verifier(self,validate):
        env=MagicMock()
        cfg=env['pos.config'].browse(4).exists.return_value
        menu=env.ref.return_value
        menu.company_id=cfg.company_id
        menu.register_id=False
        menu.enabled=False
        cfg.id=4
        bridge.configure(env)
        menu.write.assert_called_once_with({'enabled':True,'register_id':4})
        menu.register_id=MagicMock()
        with self.assertRaises(RuntimeError):
            bridge.configure(env)

    def test_comparison(self):
        menu=MagicMock()
        menu._snapshot.return_value=dict(items=[dict(id=1,name='Tea',price=1)],categories=[])
        data=dict(items=[dict(id='1',name='Tea',price=1,image='photo')],categories=[])
        self.assertEqual(bridge.compare(menu,data),(1,0,1))
        data['items'][0]['price']=2
        with self.assertRaises(ValueError):
            bridge.compare(menu,data)
