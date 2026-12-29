import copy
import unittest

from strip_sponsors import (
    replace,
    strip_api_endpoints,
    strip_index_controller,
    strip_index_page,
    strip_json,
    strip_login_page,
    strip_openapi_runtime_contracts,
    strip_overview_global_range_test,
    strip_palette,
    strip_panel_routes,
    strip_query_keys,
    strip_routes_contract_test,
    strip_sidebar,
)


class SponsorTransformTests(unittest.TestCase):
    def test_sidebar_supports_both_original_and_upstream_removed_ad_slots(self):
        shared = """  CrownOutlined,
  HeartOutlined,
const DONATE_URL = 'https://donate.sanaei.dev/';
  | 'sponsors'
  sponsors: CrownOutlined,
function DonateButton({ ariaLabel }: { ariaLabel: string }) {
  return <a href={DONATE_URL}><HeartOutlined /></a>;
}

function DocsButton() { return <a href="https://docs.sanaei.dev/">Docs</a>; }
      { key: '/sponsors', icon: 'sponsors', title: t('menu.sponsors') },
               <DonateButton ariaLabel={t('menu.donate') || 'Donate'} />
             <DonateButton ariaLabel={t('menu.donate') || 'Donate'} />
"""
        for slots in ("", "import SponsorSlot from '@/components/sponsor/SponsorSlot';\n  <SponsorSlot slot=\"sidebar\" />\n  <SponsorSlot slot=\"sidebar\" />\n"):
            cleaned = strip_sidebar(slots + shared)
            self.assertNotIn('Sponsor', cleaned)
            self.assertNotIn('Donate', cleaned)
            self.assertIn('https://docs.sanaei.dev/', cleaned)

    def test_sidebar_supports_panel_routes_refactor_shape(self):
        # v3.11.0 builds the nav from PANEL_ROUTES; only the donate chip remains.
        sidebar = """import { PANEL_ROUTES } from '@/routes/panelRoutes';
  HeartOutlined,
const DONATE_URL = 'https://donate.sanaei.dev/';
function DonateButton({ ariaLabel }: { ariaLabel: string }) {
  return <a href={DONATE_URL}><HeartOutlined /></a>;
}

function DocsButton() { return <a href="https://docs.sanaei.dev/">Docs</a>; }
               <DonateButton ariaLabel={t('menu.donate') || 'Donate'} />
             <DonateButton ariaLabel={t('menu.donate') || 'Donate'} />
"""
        cleaned = strip_sidebar(sidebar)
        self.assertNotIn('Donate', cleaned)
        self.assertNotIn('DONATE_URL', cleaned)
        self.assertIn('https://docs.sanaei.dev/', cleaned)

    def test_translation_updates_preserve_new_protocol_and_user_ad_tag_settings(self):
        original = {
            'menu': {'sponsors': 'Sponsors', 'donate': 'Donate', 'hosts': 'Hosts'},
            'pages': {'sponsors': {'newPlacement': 'Changed ad'}, 'inbounds': {
                'mtgPendingHandshakesMaxPerIp': 'New upstream setting', 'mtgAdTagInvalid': 'Protocol validation'}},
        }
        expected = copy.deepcopy(original)
        del expected['menu']['sponsors']
        del expected['menu']['donate']
        del expected['pages']['sponsors']
        self.assertEqual(strip_json(original, 'translation'), expected)

    def test_openapi_keeps_unrelated_protocol_schemas_and_endpoints(self):
        data = {'paths': {'/sponsors': {}, '/inbounds': {'get': {}}},
                'components': {'schemas': {'panel.SponsorList': {}, 'panel.Sponsor': {}, 'MTProto': {'adTag': {}}}}}
        self.assertEqual(strip_json(data, 'openapi'), {
            'paths': {'/inbounds': {'get': {}}}, 'components': {'schemas': {'MTProto': {'adTag': {}}}}})

    def test_command_palette_keeps_neighboring_keywords(self):
        # v3.11.0 derives palette pages from PANEL_ROUTES; the keyword map still lists the route.
        text = """export const PALETTE_KEYWORDS: Record<string, string[]> = {
  '/inbounds': ['inbounds'],
  '/sponsors': ['sponsors', 'sponsor', 'partners'],
  '/settings': ['settings', 'config'],
};
"""
        self.assertEqual(strip_palette(text), """export const PALETTE_KEYWORDS: Record<string, string[]> = {
  '/inbounds': ['inbounds'],
  '/settings': ['settings', 'config'],
};
""")

    def test_command_palette_still_strips_an_inline_sponsor_page(self):
        text = """  CrownOutlined,
const pages = [
      {
        path: '/sponsors',
        title: t('menu.sponsors'),
        icon: <CrownOutlined />,
      },
      { path: '/inbounds' },
];
  '/sponsors': ['sponsors', 'sponsor', 'partners'],
"""
        cleaned = strip_palette(text)
        self.assertNotIn('sponsors', cleaned)
        self.assertIn("{ path: '/inbounds' },", cleaned)

    def test_unknown_shared_code_structure_stops_instead_of_deleting_more(self):
        with self.assertRaises(ValueError):
            strip_palette("const newLayout = { path: '/sponsors' };\n")
        with self.assertRaises(ValueError):
            replace('one one', 'one')

    def test_query_keys_tolerates_neighbor_drift(self):
        text = """export const keys = {
  sponsors: () => ['sponsors'] as const,
  server: {
    status: () => ['server', 'status'] as const,
    networkInterfaces: () => ['server', 'networkInterfaces'] as const,
  },
};
"""
        cleaned = strip_query_keys(text)
        self.assertNotIn('sponsors', cleaned)
        self.assertIn("networkInterfaces: () => ['server', 'networkInterfaces'] as const,", cleaned)
        with self.assertRaises(ValueError):
            strip_query_keys("export const keys = { server: {} };\n")

    def test_api_endpoints_removes_only_sponsor_entry_despite_braces_in_summary(self):
        text = """      {
        method: 'GET',
        path: '/csrf-token',
        response: '{\\n  "success": true\\n}',
      },
      {
        method: 'GET',
        path: '/sponsors',
        summary:
          'Logos are proxied at /sponsors/logo/{name}. Used by the login page.',
        responseSchema: 'SponsorList',
      },
      {
        method: 'POST',
        path: '/getTwoFactorEnable',
      },
"""
        cleaned = strip_api_endpoints(text)
        self.assertNotIn("'/sponsors'", cleaned)
        self.assertNotIn('SponsorList', cleaned)
        self.assertIn("path: '/csrf-token'", cleaned)
        self.assertIn("path: '/getTwoFactorEnable'", cleaned)
        with self.assertRaises(ValueError):
            strip_api_endpoints("      { method: 'GET', path: '/csrf-token' },\n")

    def test_index_and_login_pages_tolerate_neighbor_import_and_slot_drift(self):
        index_text = """import { LazyMount } from '@/components/utility';
import SponsorSlot from '@/components/sponsor/SponsorSlot';
import { setMessageInstance } from '@/utils/messageBus';
                  <OverviewActionBar />

                  <SponsorSlot slot="dashboard" />

                  {health && <div />}
"""
        cleaned_index = strip_index_page(index_text)
        self.assertNotIn('SponsorSlot', cleaned_index)
        self.assertIn('<OverviewActionBar />\n\n                  {health && <div />}', cleaned_index)

        login_text = """import { setMessageInstance } from '@/utils/messageBus';
import SponsorSlot from '@/components/sponsor/SponsorSlot';
import { pauseAnimationsUntilLeave, themeModeKey, useTheme } from '@/hooks/useTheme';
                </FormProvider>
                <SponsorSlot slot="login" variant="compact" className="login-sponsor" />
              </div>
"""
        cleaned_login = strip_login_page(login_text)
        self.assertNotIn('SponsorSlot', cleaned_login)
        self.assertIn('themeModeKey', cleaned_login)
        with self.assertRaises(ValueError):
            strip_login_page("import { themeModeKey } from '@/hooks/useTheme';\n")

    def test_panel_routes_removes_sponsors_and_retains_used_icon(self):
        template = """import {{
  ApiOutlined,
  CrownOutlined,
  DashboardOutlined,
}} from '@ant-design/icons';
const IndexPage = lazy(() => import('@/pages/index/IndexPage'));
const SponsorsPage = lazy(() => import('@/pages/sponsors/SponsorsPage'));
export const PANEL_ROUTES = [
  {{ path: '/', titleKey: 'menu.dashboard', icon: {other_icon}, component: IndexPage }},
  {{ path: '/sponsors', titleKey: 'menu.sponsors', icon: CrownOutlined, component: SponsorsPage }},
];
"""
        cleaned = strip_panel_routes(template.format(other_icon='DashboardOutlined'))
        self.assertNotIn('SponsorsPage', cleaned)
        self.assertNotIn("'/sponsors'", cleaned)
        self.assertNotIn('CrownOutlined', cleaned)

        kept = strip_panel_routes(template.format(other_icon='CrownOutlined'))
        self.assertNotIn('SponsorsPage', kept)
        self.assertIn('CrownOutlined,', kept)

    def test_index_controller_tolerates_middleware_drift_and_retains_used_deps(self):
        template = """package controller
import (
\t"github.com/mhsanaei/3x-ui/v3/internal/logger"
\t"github.com/mhsanaei/3x-ui/v3/internal/web/entity"
\t"github.com/mhsanaei/3x-ui/v3/internal/web/middleware"
)
type IndexController struct {{
\tsettingService service.SettingService
\tpanelService   panel.PanelService
}}
func (a *IndexController) initRouter(g *gin.RouterGroup) {{
\tg.GET("/", a.index)
\tg.GET("/sponsors", a.sponsors)
\tg.GET("/sponsors/logo/:name", a.sponsorLogo)

\tg.POST("/login", middleware.MaxBodyBytes(16<<10), middleware.CSRFMiddleware(getRemoteIp), a.login)
}}

// sponsors is public so the login page can render its slot; failures stay silent.
func (a *IndexController) sponsors(c *gin.Context) {{
\tlist, err := a.panelService.GetSponsors()
\tc.JSON(http.StatusOK, entity.Msg{{Success: false}})
}}

func (a *IndexController) sponsorLogo(c *gin.Context) {{
\tdata, contentType, err := a.panelService.GetSponsorLogo(c.Param("name"))
\tc.Data(http.StatusOK, contentType, data)
}}

func (a *IndexController) index(c *gin.Context) {{
{extra_body}
}}
"""
        cleaned = strip_index_controller(template.format(extra_body='\tserveDistPage(c, "login.html")'))
        self.assertNotIn('/sponsors', cleaned)
        self.assertNotIn('panelService', cleaned)
        self.assertNotIn('internal/web/entity', cleaned)
        self.assertIn('middleware.MaxBodyBytes(16<<10)', cleaned)

        kept = strip_index_controller(template.format(extra_body='\t_ = a.panelService\n\t_ = entity.Msg{}'))
        self.assertNotIn('/sponsors', kept)
        self.assertIn('panelService   panel.PanelService', kept)
        self.assertIn('internal/web/entity', kept)

    def test_routes_contract_test_drops_only_sponsors_route(self):
        text = """registry also documents (/login, /logout, /csrf-token, /sponsors,
/getTwoFactorEnable, /ws).
var contractExtraRoutes = map[string]bool{
\t"GET /csrf-token":          true,
\t"GET /sponsors":            true,
\t"POST /getTwoFactorEnable": true,
}
"""
        cleaned = strip_routes_contract_test(text)
        self.assertNotIn('/sponsors', cleaned)
        self.assertIn('(/login, /logout, /csrf-token,\n', cleaned)
        self.assertIn('"GET /csrf-token"', cleaned)
        self.assertIn('"POST /getTwoFactorEnable"', cleaned)

    def test_openapi_runtime_contracts_drops_only_sponsors_security_check(self):
        text = """  it('marks only credential-free routes as public', () => {
    expect(operation('/csrf-token', 'get').security).toEqual([]);
    expect(operation('/sponsors', 'get').security).toEqual([]);
    // CSRFMiddleware needs the session cookie, so these keep the global requirement.
    expect(operation('/login', 'post').security).toBeUndefined();
    expect(operation('/getTwoFactorEnable', 'post').security).toBeUndefined();
    expect(operation('/logout', 'post').security).toBeUndefined();
  });
"""
        cleaned = strip_openapi_runtime_contracts(text)
        self.assertNotIn('/sponsors', cleaned)
        self.assertIn("operation('/csrf-token', 'get')", cleaned)
        self.assertIn("operation('/login', 'post')", cleaned)
        self.assertIn("operation('/getTwoFactorEnable', 'post')", cleaned)
        self.assertIn("operation('/logout', 'post')", cleaned)

        without_sponsors = """  it('includes HEAD operations', () => {
    expect(operation('/{subPath}{subid}', 'head')).toBeDefined();
  });
"""
        self.assertEqual(strip_openapi_runtime_contracts(without_sponsors), without_sponsors)

        with self.assertRaises(ValueError):
            strip_openapi_runtime_contracts("    expect(operation('/sponsors', 'get').security).toBeDefined();\n")

    def test_overview_global_range_test_drops_only_sponsor_slot_mock(self):
        text = """vi.mock('@/layouts/AppSidebar', () => ({ default: () => null }));
vi.mock('@/components/sponsor/SponsorSlot', () => ({ default: () => null }));
vi.mock('@/components/viz', async (importOriginal) => {
  const original = await importOriginal<typeof import('@/components/viz')>();
  return original;
});
"""
        cleaned = strip_overview_global_range_test(text)
        self.assertNotIn('SponsorSlot', cleaned)
        self.assertIn("vi.mock('@/layouts/AppSidebar', () => ({ default: () => null }));", cleaned)
        self.assertIn("vi.mock('@/components/viz',", cleaned)

        without_mock = "vi.mock('@/layouts/AppSidebar', () => ({ default: () => null }));\n"
        self.assertEqual(strip_overview_global_range_test(without_mock), without_mock)

        with self.assertRaises(ValueError):
            strip_overview_global_range_test("import SponsorSlot from '@/components/sponsor/SponsorSlot';\n")

    def test_sidebar_retains_heart_icon_if_reused_elsewhere(self):
        sidebar = """  HeartOutlined,
const DONATE_URL = 'https://donate.sanaei.dev/';
function DonateButton({ ariaLabel }: { ariaLabel: string }) {
  return <a href={DONATE_URL}><HeartOutlined /></a>;
}

function OtherButton() { return <HeartOutlined />; }
               <DonateButton ariaLabel={t('menu.donate') || 'Donate'} />
"""
        cleaned = strip_sidebar(sidebar)
        self.assertNotIn('DonateButton', cleaned)
        self.assertIn('HeartOutlined,', cleaned)


if __name__ == '__main__':
    unittest.main()
