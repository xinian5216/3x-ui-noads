"""Remove dedicated advertising modules and guarded placements by structure."""
import json
import re
import shutil
from pathlib import Path

AD_FILES = (
    'frontend/src/api/queries/useSponsorsQuery.ts',
    'frontend/src/lib/sponsors.ts',
    'frontend/src/test/sponsors.test.tsx',
    'internal/web/service/panel/sponsor.go',
    'internal/web/service/panel/sponsor_test.go',
)
AD_DIRECTORIES = ('frontend/src/components/sponsor', 'frontend/src/pages/sponsors')

def replace(text, pattern, allowed=(1,)):
    changed, count = re.subn(pattern, '', text, flags=re.M)
    if count not in allowed:
        raise ValueError(f'Advertising integration changed: expected {allowed} matches, found {count}: {pattern}')
    return changed

def strip_sidebar(text):
    text = replace(text, r"^import SponsorSlot from ['\"]@/components/sponsor/SponsorSlot['\"];\n", (0, 1))
    # v3.10.2 removed both sidebar slots upstream; v3.10.0 has two.
    text = replace(text, r'^\s*<SponsorSlot\b[\s\S]*?/>\n', (0, 2))
    # v3.11.0+ builds the nav from PANEL_ROUTES; strip_panel_routes drops the sponsors entry there.
    for pattern in (
        r'^[ \t]*CrownOutlined,\n', r"^  \| 'sponsors'\n", r'^  sponsors: CrownOutlined,\n',
        r"^      \{ key: '/sponsors', icon: 'sponsors', title: t\('menu.sponsors'\) \},\n",
    ):
        text = replace(text, pattern, (0, 1))
    for pattern in (
        r"^const DONATE_URL = ['\"][^'\"\n]+['\"];\n",
        r'^function DonateButton\([^\n]+\) \{\n(?:(?!^\}\n)[\s\S])*?^\}\n\n?',
    ):
        text = replace(text, pattern)
    without_heart = replace(text, r'^[ \t]*HeartOutlined,\n')
    if not re.search(r'\bHeartOutlined\b', without_heart):
        text = without_heart
    return replace(text, r'^[ \t]*<DonateButton\b[^>]*/>\n', (1, 2))

def strip_palette(text):
    # v3.11.0+ builds the palette from PANEL_ROUTES; the keyword map still lists the route.
    text = replace(text, r'^[ \t]*CrownOutlined,\n', (0, 1))
    text = replace(text, r"^      \{\n        path: '/sponsors',\n[\s\S]*?^      \},\n", (0, 1))
    return replace(text, r"^[ \t]*['\"]/sponsors['\"]:\s*\[[^\]]*\],\n")

def strip_query_keys(text):
    return replace(text, r"^[ \t]*sponsors:\s*\(\)\s*=>\s*\['sponsors'\]\s*as\s*const,\n")

def strip_api_endpoints(text):
    return replace(
        text,
        r"^(?P<indent>[ \t]+)\{\n(?P=indent)[ \t]+method:\s*['\"]GET['\"],\n(?P=indent)[ \t]+path:\s*['\"]/sponsors['\"],\n(?:(?:(?P=indent)[ \t]+.*|)\n)*?(?P=indent)\},\n",
    )

def strip_index_page(text):
    text = replace(text, r"^import SponsorSlot from ['\"]@/components/sponsor/SponsorSlot['\"];\n")
    return replace(text, r'^[ \t]*<SponsorSlot\b[^>]*\bslot=(?:"dashboard"|\'dashboard\')[^>]*/>\n\n?')

def strip_login_page(text):
    text = replace(text, r"^import SponsorSlot from ['\"]@/components/sponsor/SponsorSlot['\"];\n")
    return replace(text, r'^[ \t]*<SponsorSlot\b[^>]*\bslot=(?:"login"|\'login\')[^>]*/>\n')

def strip_panel_routes(text):
    text = replace(text, r"^const SponsorsPage = lazy\(\(\) => import\(['\"]@/pages/sponsors/SponsorsPage['\"]\)\);\n")
    text = replace(text, r"^[ \t]*\{[^\n]*path:\s*['\"]/sponsors['\"][^\n]*component:\s*SponsorsPage[^\n]*\},\n")
    without_crown = replace(text, r'^[ \t]*CrownOutlined,\n')
    return without_crown if not re.search(r'\bCrownOutlined\b', without_crown) else text

def strip_index_controller(text):
    text = replace(text, r'^\t+g\.GET\("/sponsors", a\.sponsors\)\n')
    text = replace(text, r'^\t+g\.GET\("/sponsors/logo/:name", a\.sponsorLogo\)\n')
    text = replace(text, r'(?:^//[^\n]*\n)*^func \(a \*IndexController\) sponsors\(c \*gin\.Context\) \{\n(?:(?!^\}\n)[\s\S])*?^\}\n\n?')
    text = replace(text, r'(?:^//[^\n]*\n)*^func \(a \*IndexController\) sponsorLogo\(c \*gin\.Context\) \{\n(?:(?!^\}\n)[\s\S])*?^\}\n\n?')
    without_panel_service = replace(text, r'^\t+panelService\s+panel\.PanelService\n')
    if not re.search(r'\bpanelService\b', without_panel_service):
        text = without_panel_service
    without_entity = replace(text, r'^\t+"github\.com/mhsanaei/3x-ui/v3/internal/web/entity"\n')
    if not re.search(r'\bentity\.', without_entity):
        text = without_entity
    return text

def strip_routes_contract_test(text):
    text = replace(text, r'^\t+"GET /sponsors":\s*true,\n')
    return replace(text, r' /sponsors,', (0, 1))

def strip_openapi_runtime_contracts(text):
    allowed = (1,) if '/sponsors' in text else (0,)
    return replace(
        text,
        r"^[ \t]*expect\(operation\(['\"]/sponsors['\"],\s*['\"]get['\"]\)\.security\)\.toEqual\(\[\]\);\n",
        allowed,
    )

def strip_overview_global_range_test(text):
    allowed = (1,) if 'SponsorSlot' in text else (0,)
    return replace(
        text,
        r"^[ \t]*vi\.mock\(['\"]@/components/sponsor/SponsorSlot['\"],\s*\(\)\s*=>\s*\(\{\s*default:\s*\(\)\s*=>\s*null\s*\}\)\);\n",
        allowed,
    )

def strip_json(data, kind):
    if kind == 'translation':
        for key in ('sponsors', 'donate'):
            data.get('menu', {}).pop(key, None)
        data.get('pages', {}).pop('sponsors', None)
    else:
        data.get('paths', {}).pop('/sponsors', None)
        schemas = data.get('components', {}).get('schemas', {})
        for key in list(schemas):
            if key.split('.')[-1] in ('Sponsor', 'SponsorList'):
                del schemas[key]
    return data

def strip_sponsors(root):
    root = Path(root).resolve()
    edits = []
    for name, transform in (
        ('frontend/src/api/queryKeys.ts', strip_query_keys),
        ('frontend/src/pages/api-docs/endpoints.ts', strip_api_endpoints),
        ('frontend/src/pages/index/IndexPage.tsx', strip_index_page),
        ('frontend/src/pages/login/LoginPage.tsx', strip_login_page),
        ('frontend/src/routes/panelRoutes.tsx', strip_panel_routes),
        ('frontend/src/layouts/AppSidebar.tsx', strip_sidebar),
        ('frontend/src/components/command-palette/CommandPalette.tsx', strip_palette),
        ('internal/web/controller/index.go', strip_index_controller),
        ('internal/web/routes_contract_test.go', strip_routes_contract_test),
    ):
        file = root / name
        edits.append((file, transform(file.read_text(encoding='utf-8'))))
    for name, transform in (
        ('frontend/src/test/openapi-runtime-contracts.test.ts', strip_openapi_runtime_contracts),
        ('frontend/src/test/overview-global-range.test.tsx', strip_overview_global_range_test),
    ):
        file = root / name
        if file.exists():
            edits.append((file, transform(file.read_text(encoding='utf-8'))))
    for file in (root / 'internal/web/translation').glob('*.json'):
        data = strip_json(json.loads(file.read_text(encoding='utf-8')), 'translation')
        edits.append((file, json.dumps(data, indent=2, ensure_ascii=False) + '\n'))
    for name in ('frontend/public/openapi.json', 'docs/public/openapi.json'):
        file = root / name
        data = strip_json(json.loads(file.read_text(encoding='utf-8')), 'openapi')
        edits.append((file, json.dumps(data, indent=2, ensure_ascii=False) + '\n'))
    for name in (*AD_FILES, *AD_DIRECTORIES):
        file = root / name
        if not file.resolve().is_relative_to(root) or not file.exists():
            raise ValueError('Dedicated advertising module moved; review required: ' + name)
    for file, text in edits:
        file.write_text(text, encoding='utf-8', newline='\n')
    for name in AD_FILES:
        (root / name).unlink()
    for name in AD_DIRECTORIES:
        shutil.rmtree(root / name)
