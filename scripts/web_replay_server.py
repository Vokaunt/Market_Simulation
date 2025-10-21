from __future__ import annotations
import http.server
import os
import socketserver
import sys
import json
import subprocess
import time
from datetime import datetime
from urllib.parse import unquote
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(ROOT, 'web')
OUTPUTS_DIR = os.path.join(ROOT, 'outputs')
CONFIGS_DIR = os.path.join(ROOT, 'configs')
DEFAULT_CONFIG_PATH = os.path.join(CONFIGS_DIR, 'default.toml')
try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib
def _json_response(handler: http.server.SimpleHTTPRequestHandler, status: int, data: dict) -> None:
    payload = json.dumps(data).encode('utf-8')
    handler.send_response(status)
    handler.send_header('Content-Type', 'application/json')
    handler.send_header('Content-Length', str(len(payload)))
    handler.end_headers()
    handler.wfile.write(payload)
def _load_default_config_dict() -> dict:
    if not os.path.exists(DEFAULT_CONFIG_PATH):
        return {}
    with open(DEFAULT_CONFIG_PATH, 'rb') as f:
        return tomllib.load(f)
def _dump_toml(cfg: dict) -> str:
    lines: list[str] = []
    sim = cfg.get('simulation', {}) or {}
    lines.append('[simulation]')
    def _wkv(k, v):
        if isinstance(v, str):
            lines.append(f'{k} = "{v}"')
        elif isinstance(v, bool):
            lines.append(f'{k} = {str(v).lower()}')
        else:
            lines.append(f'{k} = {v}')
    for k in ('start_time','hours','step_minutes','seed','total_supply','holders_count','holders_cash','holders_seed'):
        if k in sim:
            _wkv(k, sim[k])
    def _inline_table(d: dict) -> str:
        parts = []
        for kk, vv in d.items():
            if isinstance(vv, str):
                parts.append(f'{kk} = "{vv}"')
            elif isinstance(vv, bool):
                parts.append(f'{kk} = {str(vv).lower()}')
            elif isinstance(vv, (int, float)):
                parts.append(f'{kk} = {vv}')
            elif isinstance(vv, list):
                arr = ', '.join([f'"{x}"' if isinstance(x, str) else str(x) for x in vv])
                parts.append(f'{kk} = [{arr}]')
        return '{ ' + ', '.join(parts) + ' }'
    for item in cfg.get('feeds', []) or []:
        lines.append('')
        lines.append('[[feeds]]')
        for k in ('name','class'):
            if k in item:
                _wkv(k, item[k])
        params = item.get('params', {}) or {}
        lines.append(f"params = {_inline_table(params)}")
    for item in cfg.get('venues', []) or []:
        lines.append('')
        lines.append('[[venues]]')
        for k in ('name','class'):
            if k in item:
                _wkv(k, item[k])
        params = item.get('params', {}) or {}
        lines.append(f"params = {_inline_table(params)}")
    for item in cfg.get('actors', []) or []:
        lines.append('')
        lines.append('[[actors]]')
        for k in ('name','class','venue'):
            if k in item:
                _wkv(k, item[k])
        chans = item.get('channels', []) or []
        if chans:
            arr = ', '.join([f'"{x}"' for x in chans])
            lines.append(f'channels = [{arr}]')
        strategy = item.get('strategy') or item.get('params') or {}
        lines.append(f"strategy = {_inline_table(strategy)}")
    return '\n'.join(lines) + '\n'
class Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path: str) -> str:
        path = path.split('?', 1)[0].split('#', 1)[0]
        if path == '/':
            return os.path.join(WEB_DIR, 'index.html')
        if path in ('/index.html', '/app.js', '/styles.css'):
            return os.path.join(WEB_DIR, path.lstrip('/'))
        if path.startswith('/outputs/'):
            rel = path[len('/outputs/'):]
            rel = os.path.normpath(unquote(rel)).replace('..', '')
            return os.path.join(OUTPUTS_DIR, rel)
        return os.path.join(WEB_DIR, '___404___')
    def do_GET(self):
        if self.path.startswith('/api/list'):
            self._handle_list()
            return
        if self.path.startswith('/api/tree'):
            self._handle_tree()
            return
        if self.path.startswith('/api/components'):
            self._handle_components()
            return
        if self.path.startswith('/api/config/schema'):
            self._handle_schema()
            return
        if self.path.startswith('/api/config/default'):
            self._handle_default_config()
            return
        return super().do_GET()
    def do_POST(self):
        if self.path.startswith('/api/run'):
            self._handle_run()
            return
        self.send_response(404)
        self.end_headers()
    def _handle_list(self):
        os.makedirs(OUTPUTS_DIR, exist_ok=True)
        files = []
        for name in os.listdir(OUTPUTS_DIR):
            if not name.lower().endswith('.csv'):
                continue  # continue statement
            full = os.path.join(OUTPUTS_DIR, name)
            try:
                st = os.stat(full)
                base = os.path.splitext(name)[0]
                man_path = os.path.join(OUTPUTS_DIR, base + '.json')
                meta = None
                if os.path.exists(man_path):
                    try:
                        with open(man_path, 'r', encoding='utf-8') as mf:
                            meta = json.load(mf)
                    except Exception:
                        meta = None
                files.append({
                    'name': name,
                    'size': st.st_size,
                    'mtime': datetime.fromtimestamp(st.st_mtime).isoformat(),
                    'manifest': bool(meta),
                    'label': (meta or {}).get('label'),
                    'parent': (meta or {}).get('parent'),
                })
            except OSError:
                continue  # continue statement
        files.sort(key=lambda x: x['mtime'], reverse=True)
        data = {'files': files}
        _json_response(self, 200, data)
    def _handle_tree(self):
        os.makedirs(OUTPUTS_DIR, exist_ok=True)
        manifests = {}
        for name in os.listdir(OUTPUTS_DIR):
            if name.lower().endswith('.json') and name.startswith('run_'):
                try:
                    with open(os.path.join(OUTPUTS_DIR, name), 'r', encoding='utf-8') as mf:
                        m = json.load(mf)
                        manifests[m.get('csv')] = m
                except Exception:
                    continue  # continue statement
        nodes = {}
        for csv_abs, m in manifests.items():
            csv_name = os.path.basename(csv_abs) if csv_abs else None
            if not csv_name:
                continue  # continue statement
            nodes[csv_name] = {
                'name': csv_name,
                'label': m.get('label'),
                'parent_csv': os.path.basename((m.get('parent') or {}).get('base_csv') or '') or None,
                'start_step': (m.get('parent') or {}).get('start_step'),
                'children': [],
            }
        for name, node in nodes.items():
            parent = node['parent_csv']
            if parent and parent in nodes:
                nodes[parent]['children'].append(name)
        roots = [n for n in nodes if not nodes[n]['parent_csv']]
        tree = {
            'nodes': nodes,
            'roots': roots,
        }
        _json_response(self, 200, tree)
    def _handle_schema(self):
        # Base schema
        schema = {
            'simulation': {
                'start_time': {'type': 'string', 'format': 'date-time', 'desc': 'ISO start time'},
                'hours': {'type': 'integer', 'min': 0, 'desc': 'Simulation length (hours)'},
                'step_minutes': {'type': 'integer', 'min': 1, 'desc': 'Step granularity (minutes)'},
                'seed': {'type': 'integer', 'desc': 'Global seed'},
                'total_supply': {'type': 'number', 'desc': 'Total units supply'},
                'holders_count': {'type': 'integer', 'desc': 'Number of passive holders'},
                'holders_cash': {'type': 'number', 'desc': 'Initial cash per holder'},
                'holders_seed': {'type': 'integer', 'desc': 'Holders allocation seed'},
            },
            'feeds': {
                'item': {
                    'name': {'type': 'string'},
                    'class': {'type': 'string'},
                    'params': {'type': 'object'}
                }
            },
            'venues': {
                'item': {
                    'name': {'type': 'string'},
                    'class': {'type': 'string'},
                    'params': {'type': 'object'}
                }
            },
            'actors': {
                'item': {
                    'name': {'type': 'string'},
                    'class': {'type': 'string'},
                    'venue': {'type': 'string'},
                    'channels': {'type': 'array'},
                    'strategy': {'type': 'object'}
                }
            },
            'runtime': {
                'realtime': {'type': 'boolean', 'default': False},
                'speed': {'type': 'number', 'default': 1.0},
            },
            'branching': {
                'from_csv': {'type': 'string', 'nullable': True},
                'start_step': {'type': 'integer', 'nullable': True},
                'steps': {'type': 'integer', 'nullable': True},
                'label': {'type': 'string', 'nullable': True},
            }
        }
        # Attempt to enrich with per-actor strategy PARAM_SPEC from default config
        try:
            cfg = _load_default_config_dict() or {}
            actors = cfg.get('actors') or []
            strat_specs: list[dict] = []
            for a in actors:
                s = a.get('strategy') or {}
                cls_path = s.get('class') if isinstance(s, dict) else None
                spec = None
                if cls_path and isinstance(cls_path, str) and cls_path.startswith('marketsim.strategies.'):
                    try:
                        from marketsim.core.registry import load_class
                        Strat = load_class(cls_path)
                        spec = getattr(Strat, 'PARAM_SPEC', None)
                    except Exception:
                        spec = None
                strat_specs.append({'actor': a.get('name'), 'class': cls_path, 'params': spec})
            schema['strategies'] = strat_specs
        except Exception:
            pass
        _json_response(self, 200, schema)
    def _handle_default_config(self):
        cfg = _load_default_config_dict() or {}
        _json_response(self, 200, cfg)
    def _handle_components(self):
        """List available strategies (and optionally other components)."""
        result = {"strategies": []}
        try:
            import pkgutil, importlib
            base_pkg = 'marketsim.strategies'
            pkg = importlib.import_module(base_pkg)
            for modinfo in pkgutil.iter_modules(pkg.__path__):
                mod_name = f"{base_pkg}.{modinfo.name}"
                try:
                    mod = importlib.import_module(mod_name)
                except Exception:
                    continue
                for attr_name in dir(mod):
                    if attr_name.startswith('_'):
                        continue
                    try:
                        obj = getattr(mod, attr_name)
                        spec = getattr(obj, 'PARAM_SPEC', None)
                        if isinstance(spec, dict):
                            result["strategies"].append({
                                "class": f"{mod_name}.{attr_name}",
                                "name": attr_name,
                                "params": spec,
                            })
                    except Exception:
                        continue
        except Exception:
            pass
        _json_response(self, 200, result)
    def _handle_run(self):
        length = int(self.headers.get('Content-Length', '0') or '0')
        body = self.rfile.read(length) if length > 0 else b'{}'
        try:
            req = json.loads(body.decode('utf-8'))
        except Exception:
            _json_response(self, 400, {'error': 'Invalid JSON'})
            return
        cfg = req.get('config') or {}
        runtime = req.get('runtime') or {}
        branch = req.get('branching') or {}
        os.makedirs(OUTPUTS_DIR, exist_ok=True)
        ts = datetime.now().strftime('%Y%m%d_%H%M%S')
        tmp_toml = os.path.join(OUTPUTS_DIR, f'_tmp_{ts}.toml')
        try:
            toml_text = _dump_toml(cfg)
            with open(tmp_toml, 'w', encoding='utf-8') as f:
                f.write(toml_text)
        except Exception as e:
            _json_response(self, 400, {'error': f'Failed to write TOML: {e}'})
            return
        cmd = [sys.executable, os.path.join(ROOT, 'scripts', 'run_simulation.py'), '--config', tmp_toml]
        if runtime.get('realtime'):
            cmd.append('--realtime')
        if 'speed' in runtime:
            cmd.extend(['--speed', str(runtime.get('speed', 1.0))])
        if branch.get('from_csv'):
            cmd.extend(['--from-csv', branch['from_csv']])
        if branch.get('start_step') is not None:
            cmd.extend(['--start-step', str(int(branch['start_step']))])
        if branch.get('steps') is not None:
            cmd.extend(['--steps', str(int(branch['steps']))])
        if branch.get('label'):
            cmd.extend(['--label', str(branch['label'])])
        before = set(os.listdir(OUTPUTS_DIR))
        try:
            proc = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
        except Exception as e:
            _json_response(self, 500, {'error': f'Failed to start run: {e}'})
            return
        after = set(os.listdir(OUTPUTS_DIR))
        added = sorted([n for n in (after - before) if n.startswith('run_')], reverse=True)
        try:
            os.remove(tmp_toml)
        except Exception:
            pass  # pass statement
        if proc.returncode != 0:
            _json_response(self, 500, {'error': 'Run failed', 'stderr': proc.stderr, 'stdout': proc.stdout})
            return
        new_csv = None
        new_json = None
        for name in added:
            if name.endswith('.csv') and not new_csv:
                new_csv = name
            if name.endswith('.json') and not new_json:
                new_json = name
        _json_response(self, 200, {'csv': new_csv, 'manifest': new_json, 'stdout': proc.stdout})
def main():
    port = 8000
    if len(sys.argv) > 1:
        try:
            port = int(sys.argv[1])
        except Exception:
            pass  # pass statement
    os.chdir(ROOT)
    with socketserver.TCPServer(("127.0.0.1", port), Handler) as httpd:
        print(f"MarketSim Web Replay Server running at http://127.0.0.1:{port}")
        print("Serving web/ and outputs/ directories. Press Ctrl+C to stop.")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down...")
if __name__ == '__main__':
    main()
