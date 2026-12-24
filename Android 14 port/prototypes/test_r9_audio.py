import unittest
from dataclasses import replace
from r9_audio import (CLIENT, SERVER, PROXY, STUB, Mock, request, playback,
                      config, gain, output, scalar)

class Contract(unittest.TestCase):
    def setUp(self):
        self.mock = Mock()
        self.send = self.mock.accept

    def test_proxy_stub(self):
        self.assertEqual(PROXY, STUB)
        self.assertEqual(len(PROXY), 10)
        self.assertEqual({SERVER[n] for n in CLIENT.values()}, set(PROXY))
        for name,n in CLIENT.items():
            self.assertEqual(SERVER[n],name)
        self.assertEqual(STUB['openOutputStream'],
                         ['Int32','Buffer48','embedded','Buffer88','Int32','Buffer16','embedded'])
        self.assertEqual(STUB['setCodecParam'],['Uint32']*4)

    def test_stream(self):
        for rate in (44100,96000):
            self.mock.restart()
            r = self.send(playback(rate))
            self.assertEqual((r.status,r.result,r.values),('OK','OK',('mock-IStreamOut',config(rate))))
            self.assertEqual(self.send(playback()).result,'INVALID_STATE')

    def test_suggested(self):
        r = self.send(playback(12345))
        self.assertEqual((r.result,r.values),('INVALID_ARGUMENTS',(None,config(44100))))
        self.assertIsNone(self.mock.stream)

    def test_stock_collisions(self):
        for msg,n in ((playback(),9),(request('setMasterVolume',0.25),2),
                      (request('setMasterMute',True),6)):
            with self.assertRaises(ValueError):
                self.send(replace(msg,number=n))
        self.assertIsNone(self.mock.stream)
        self.assertIsNone(self.mock.volume)

    def test_malformed(self):
        m=playback()
        h,d,c,f,s=m.fields
        for fields in [(h,d,c,f),(h,d,c,f,s,s),(h,c,d,f,s),
                       (h,d,replace(c,root=bytes(87)),f,s),(h,d,c,f,replace(s,children=()))]:
            with self.assertRaises(ValueError):
                self.send(replace(m,fields=fields))
        for change in (dict(token='bad'),dict(number=999)):
            with self.assertRaises(ValueError):
                self.send(replace(m,**change))
        self.assertIsNone(self.mock.stream)

    def test_output_modes(self):
        self.send(playback())
        for tile,idx,n in [('line',0,0),('line',1,1),('line',2,2),('balanced',0,3),('balanced',1,4)]:
            self.assertEqual(self.send(output(tile,idx)).result,'OK')
            self.assertEqual(self.send(request('getCodecParam',5)).values,(n,0,0))
        self.assertEqual(self.send(request('setOutputState',0,1)).result,'NOT_SUPPORTED')
        with self.assertRaises(ValueError):
            output('balanced',2)

    def test_control_guards(self):
        self.assertEqual(self.send(gain(1)).result,'INVALID_STATE')
        self.send(playback())
        for msg in (gain(99),request('setCodecParam',2,1,1,0),request('setCodecParam',99,1,0,0),
                    request('setMasterVolumeDac',999),request('setMasterVolume',float('nan'))):
            self.assertEqual(self.send(msg).result,'INVALID_ARGUMENTS')
        for v in (-1,2**32,True):
            with self.assertRaises(ValueError):
                gain(v)
        self.assertEqual(self.mock.controls,{})

    def test_separate_volumes(self):
        self.send(playback())
        self.send(request('setMasterVolume',0.25))
        self.send(request('setMasterVolumeDac',17))
        self.assertEqual(self.mock.volume,17)
        self.assertEqual(self.send(request('getMasterVolume')).values,(0.25,))
        self.assertEqual(request('setMasterVolumeDac',17).fields,(('Uint32',b'\x11\0\0\0'),))

    def test_restart_and_route(self):
        unmute=request('setMasterMute',False)
        self.send(playback())
        self.assertEqual(self.send(unmute).result,'INVALID_STATE')
        for cmd in (output('line',2),gain(1),request('setMasterVolumeDac',1),unmute):
            self.assertEqual(self.send(cmd).result,'OK')
        self.assertEqual(self.send(request('getCodecParam',2)).values,(1,0,0))
        self.assertFalse(self.mock.muted)
        self.assertEqual(self.send(output('balanced',0)).result,'INVALID_STATE')
        self.send(request('setMasterMute',True))
        self.send(output('balanced',0))
        self.assertIsNone(self.mock.volume)
        self.assertEqual(self.send(unmute).result,'INVALID_STATE')
        self.mock.restart()
        self.assertTrue(self.send(request('getMasterMute')).values[0])
        self.assertIsNone(self.mock.stream)
        self.assertEqual(self.mock.controls,{})

if __name__=='__main__':
    unittest.main()
