"""Portrait orientation, mocked: no ComfyUI, no GPU, no Ollama.
Run: python3 -m unittest test.test_portrait -v"""
import json
import os
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'server'))
_tmp = tempfile.mkdtemp(prefix='vf-portrait-')
os.environ.setdefault('VIDEOFORGE_DATA', os.path.join(_tmp, 'data'))
os.environ.setdefault('VIDEOFORGE_OUT', os.path.join(_tmp, 'output'))

from PIL import Image  # noqa: E402

from core import render, store, workflows  # noqa: E402

try:
    import flask  # noqa: F401,E402
    _HAS_FLASK = True
except ImportError:
    _HAS_FLASK = False

SIZED_NODES = ('WanFunInpaintToVideo', 'Wan22ImageToVideoLatent', 'WanImageToVideo')
# landscape sizes come from the BACKENDS table; portrait is the same size turned on its side
LANDSCAPE = {'fun13b': (832, 480), 'ti2v5b': (960, 544), 'i2v14b': (832, 480), 'i2v14b_fast': (832, 480)}
PORTRAIT = {'fun13b': (480, 832), 'ti2v5b': (544, 960), 'i2v14b': (480, 832), 'i2v14b_fast': (480, 832)}


def still(name='p.png'):
    p = os.path.join(_tmp, name)
    Image.new('RGB', (36, 64), (10, 20, 30)).save(p)
    return p


def sized(graph):
    return [(n['inputs']['width'], n['inputs']['height'])
            for n in graph.values() if n['class_type'] in SIZED_NODES]


class FakeComfy:
    def __init__(self):
        self.graphs = []

    def upload_image(self, path):
        return 'up_' + os.path.basename(path)

    def queue(self, graph):
        self.graphs.append(graph)
        return 'p1'

    def wait(self, pid, timeout_s=0, on_tick=None):
        return {'outputs': {}}

    def fetch_output(self, hist, dest):
        with open(dest, 'wb') as fh:
            fh.write(b'mp4data')
        return dest


class FakeGpu:
    GpuError = RuntimeError

    def acquire(self):
        pass

    def heartbeat(self):
        pass

    def release(self):
        pass


class SizeTest(unittest.TestCase):
    def test_size_for_every_backend_and_orientation(self):
        self.assertEqual(set(LANDSCAPE), set(workflows.BACKENDS))
        self.assertEqual(tuple(workflows.ORIENTATIONS), ('landscape', 'portrait'))
        for be in LANDSCAPE:
            self.assertEqual(workflows.size_for(be, 'landscape'), LANDSCAPE[be], be)
            self.assertEqual(workflows.size_for(be, 'portrait'), PORTRAIT[be], be)
            self.assertEqual(workflows.size_for(be), LANDSCAPE[be], be)

    def test_unknown_orientation_raises_value_error(self):
        with self.assertRaises(ValueError):
            workflows.size_for('i2v14b', 'diagonal')

    def test_unknown_backend_raises_value_error(self):
        with self.assertRaises(ValueError):
            workflows.size_for('no_such_backend', 'portrait')


class GraphTest(unittest.TestCase):
    def test_portrait_build_uses_portrait_width_and_height_on_all_three_nodes(self):
        for be in LANDSCAPE:
            g = workflows.build(be, 'x.png', 'p', 1.0, orientation='portrait')
            self.assertEqual(sized(g), [PORTRAIT[be]], be)

    def test_default_orientation_equals_explicit_landscape_and_old_sizes(self):
        for be in LANDSCAPE:
            default = workflows.build(be, 'x.png', 'p', 3.0, seed=9)
            explicit = workflows.build(be, 'x.png', 'p', 3.0, seed=9, orientation='landscape')
            self.assertEqual(default, explicit, be)
            self.assertEqual(sized(default), [LANDSCAPE[be]], be)

    def test_explicit_width_and_height_win_over_orientation(self):
        g = workflows.build('i2v14b', 'x.png', 'p', 1.0, orientation='portrait', width=320, height=576)
        self.assertEqual(sized(g), [(320, 576)])


class ShotTest(unittest.TestCase):
    def test_shot_without_orientation_key_loads_as_landscape(self):
        s = store.new_shot('old-shot', still(), 'p')
        path = store._shot_path(s['id'])
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
        data.pop('orientation', None)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh)
        self.assertEqual(store.get_shot(s['id'])['orientation'], 'landscape')

    def test_invalid_orientation_is_store_error_listing_valid_values(self):
        s = store.new_shot('bad-orient', still(), 'p')
        with self.assertRaises(store.StoreError) as cm:
            store.save_shot({'id': s['id'], 'orientation': 'diagonal'})
        msg = str(cm.exception)
        for choice in workflows.ORIENTATIONS:
            self.assertIn(choice, msg)


class ResolveTest(unittest.TestCase):
    def test_resolve_passes_the_orientation_override(self):
        s = store.new_shot('resolve-orient', still(), 'p')
        r = render.resolve(s['id'], {'orientation': 'portrait'})
        self.assertIn('portrait', repr(r))


class RenderTest(unittest.TestCase):
    def setUp(self):
        self.fc = FakeComfy()
        render.comfy, render.gpu = self.fc, FakeGpu()
        self.shot = store.new_shot('render-portrait', still(), 'saved prompt')

    def run_job(self, **over):
        jid = render.submit(self.shot['id'], over)
        for _ in range(100):
            j = render.job(jid)
            if j['status'] in ('done', 'error'):
                return j
            time.sleep(0.05)
        self.fail('job did not finish')

    def test_portrait_render_records_480x832_in_clip_meta(self):
        # the default backend is i2v14b: landscape 832x480 turned on its side is 480x832
        j = self.run_job(orientation='portrait')
        self.assertEqual(j['status'], 'done', j.get('error'))
        self.assertEqual(sized(self.fc.graphs[-1]), [(480, 832)])
        clip = store.list_clips(self.shot['id'])[0]
        self.assertEqual((clip['width'], clip['height'], clip['orientation']), (480, 832, 'portrait'))


@unittest.skipUnless(_HAS_FLASK, 'Flask not installed')
class OptionsTest(unittest.TestCase):
    def test_api_options_shape(self):
        import app as forge
        o = forge.app.test_client().get('/api/options').get_json()
        self.assertEqual(o['orientations'], list(workflows.ORIENTATIONS))
        self.assertEqual(o['default_orientation'], 'landscape')
        be = o['backends']['i2v14b']
        self.assertEqual((be['width'], be['height']), LANDSCAPE['i2v14b'])
        self.assertEqual(be['sizes'], {'landscape': list(LANDSCAPE['i2v14b']),
                                       'portrait': list(PORTRAIT['i2v14b'])})


if __name__ == '__main__':
    unittest.main()
