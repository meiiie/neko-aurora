"""Exercise workspace search and cloud navigation against loopback fixtures."""
import functools
import http.server
import os
import threading
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from fixture_http import FixtureHTTPServer

ROOT = Path(__file__).resolve().parents[3]
OUT = os.environ.get('AURORA_BROWSER_AUDIT_DIR')


class Static(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


class Fixture:
    def __init__(self):
        self.agents = [
            {'id': 'bot-bep', 'name': 'Bếp Đỏ', 'status': 'idle', 'av': {'shape': 4, 'color': 4}},
            {'id': 'bot-davin', 'name': 'Davin', 'status': 'idle', 'av': {'shape': 2, 'color': 3}},
            {'id': 'group-team', 'name': 'Nhóm bếp', 'kind': 'group', 'members': ['bot-bep', 'bot-davin']},
        ]
        self.messages = [
            {'id': f'm{i}', 'agentId': 'bot-bep', 'role': 'agent', 'text': f'Lịch làm việc ngày {i+1}',
             't': '2026-12-02T01:00:00Z'} for i in range(85)
        ]
        self.messages[2]['text'] = 'Chuyến đầu đến **Đa\u0300** Nẵng.'
        self.messages[72]['text'] = 'Tuần sau trở lại Đà Nẵng.'
        self.held = []
        self.delay = False
        self.writes = []

    def route(self, route):
        url = urlsplit(route.request.url)
        path = url.path.removeprefix('/app/api')
        if route.request.method != 'GET':
            self.writes.append(path)
            route.fulfill(status=405)
            return
        if path == '/state':
            data = {'workspaceId': 'sample-workspace', 'agents': self.agents, 'pending': [],
                    'ai': {}, 'outbound': {}, 'secrets': []}
        elif path == '/agents/bot-bep/messages':
            if self.delay:
                self.held.append(route)
                return
            data = self.messages
        elif path.endswith('/messages'):
            data = []
        elif path == '/search' and parse_qs(url.query).get('q') == ['da nang']:
            data = {'hits': [{'agentId': 'bot-bep', 'messageId': message_id, 'name': 'Bếp Đỏ',
                              'role': 'agent', 'snippet': snippet}
                             for message_id, snippet in [('m2', 'Chuyến đầu đến Đà Nẵng.'),
                                                         ('m72', 'Tuần sau trở lại Đà Nẵng.'),
                                                         ('outside', 'Đà Nẵng trong tin cũ.')]]}
        elif path.endswith('/cloud'):
            data = {'configured': False, 'status': 'unavailable'}
        elif path == '/vault':
            data = {'items': []}
        else:
            data = {}
        route.fulfill(json=data)


def capture(page, name):
    if OUT:
        dest = Path(OUT)
        dest.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=dest / (name + '.png'))


def check(browser, url, width, locale, scheme):
    mobile = width < 900
    ctx = browser.new_context(viewport={'width': width, 'height': 740 if mobile else 840},
                              locale='vi-VN', reduced_motion='reduce', has_touch=mobile,
                              is_mobile=mobile, color_scheme=scheme, service_workers='block')
    fixture = Fixture()
    ctx.add_init_script("window.EventSource=class extends EventTarget {close(){}}")
    ctx.route('https://**', lambda route: route.abort())
    ctx.route('**/app/api/**', fixture.route)
    page = ctx.new_page()
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    try:
        page.goto(url + '/app/#bot-bep')
        ui = lambda selector: page.locator('#' + selector)
        expect(ui('messages').locator('.message-item')).to_have_count(60)
        draft = 'Bản nháp dành cho Bếp Đỏ'
        ui('input').fill(draft)
        ui('threadMore').focus()
        page.keyboard.press('ArrowDown')
        expect(ui('tmProfile')).to_be_focused()
        page.keyboard.press('End')
        expect(ui('tmShare')).to_be_focused()
        page.keyboard.press('Home')
        page.keyboard.press('ArrowDown')
        expect(ui('tmFind')).to_be_focused()
        page.keyboard.press('Enter')
        expect(ui('findInput')).to_be_focused()
        ui('findInput').fill('DA NANG')
        expect(ui('findCount')).to_have_text('Tin nhắn 2 / 2')
        active = ui('messages').locator('.message-item:has(.msg[data-find-current])')
        expect(active).to_have_attribute('data-message-id', 'm72')
        page.keyboard.press('Shift+Enter')
        expect(active).to_have_attribute('data-message-id', 'm2')
        expect(ui('findCount')).to_have_text('Tin nhắn 1 / 2')
        if page.evaluate("!!window.CSS?.highlights && !!window.Highlight"):
            assert page.evaluate("[...CSS.highlights.get('aurora-find')].map(r => r.toString().normalize('NFC')).join('')") == 'Đà Nẵng'
        expect(active.locator('strong')).to_have_text('Đa\u0300')
        page.evaluate('window.__AURORA.reload()')
        expect(active).to_have_attribute('data-message-id', 'm2')
        ui('findInput').dispatch_event('keydown', {'key': 'Enter', 'isComposing': True})
        expect(active).to_have_attribute('data-message-id', 'm2')
        ui('findNext').click()
        expect(active).to_have_attribute('data-message-id', 'm72')
        ui('findPrev').click()
        expect(active).to_have_attribute('data-message-id', 'm2')
        expect(active).to_be_in_viewport()
        assert ui('findBar').evaluate("""bar => {
          const pane = bar.closest('#thread').getBoundingClientRect(), box = bar.getBoundingClientRect();
          const controls = [...bar.querySelectorAll('input, button')].map(n => n.getBoundingClientRect());
          return box.left >= pane.left - 1 && box.right <= pane.right + 1
            && controls.every(r => r.width > 0 && r.left >= box.left && r.right <= box.right + 1)
            && bar.nextElementSibling.getBoundingClientRect().top >= box.bottom - 1;
        }""")
        capture(page, f'chat-find-{width}-{scheme}')
        if locale != 'vi':
            page.evaluate('(lang) => window.__I18N.set(lang)', locale)
            expect(ui('findPrev')).not_to_have_attribute('aria-label', 'Tin khớp trước')
            expect(ui('findCount')).not_to_have_text('Tin nhắn 1 / 2')
        ui('findInput').fill('xyz-no-such-message')
        expect(ui('findNext')).to_be_disabled()
        expect(ui('findCount')).not_to_be_empty()
        page.keyboard.press('Escape')
        expect(ui('findBar')).not_to_be_visible()
        expect(ui('threadMore')).to_be_focused()
        expect(ui('input')).to_have_value(draft)
        page.evaluate("window.__I18N.set('vi')")
        ui('threadMore').click()
        ui('tmCloud').click()
        expect(ui('cloudBot')).to_have_value('bot-bep')
        expect(ui('cloudOpen')).to_be_disabled()
        if width == 360:
            page.set_viewport_size({'width': 568, 'height': 320})
            screen = ui('cloudDialog').locator('.cloud-screen')
            screen.scroll_into_view_if_needed()
            expect(screen).to_be_in_viewport(ratio=0.95)
            capture(page, 'cloud-landscape')
            ui('cloudDialog').locator('.cloud-privacy').scroll_into_view_if_needed()
            expect(ui('cloudDismiss')).to_be_in_viewport(ratio=1)
            page.set_viewport_size({'width': 360, 'height': 740})
        page.keyboard.press('Escape')
        expect(ui('threadMore')).to_be_focused()
        ui('input').focus()
        page.keyboard.press('Control+k')
        ui('workspaceQuery').fill('may tinh cloud')
        expect(ui('workspaceResults').get_by_role('option')).to_have_count(1)
        ui('workspaceQuery').fill('zalo')
        expect(ui('workspaceResults').get_by_role('option')).to_have_count(1)
        page.keyboard.press('Enter')
        expect(ui('cloudBot')).to_have_value('bot-bep')
        expect(ui('cloudDialog')).to_be_visible()
        page.keyboard.press('Escape')
        expect(ui('input')).to_be_focused()
        if not mobile:
            ui('workspaceMenuButton').click()
            page.locator('[data-workspace-action="cloud"]').click()
            expect(ui('cloudDialog')).to_be_visible()
            page.keyboard.press('Escape')
            expect(ui('workspaceMenuButton')).to_be_focused()

        if mobile:
            ui('backBtn').click()
        expect(ui('search')).to_be_visible()
        ui('search').fill('bep do')
        expect(ui('rows').locator('[data-id="bot-bep"]')).to_be_visible()
        ui('search').fill('da nang')
        result = ui('rows').locator('.hit-b').filter(has_text='Chuyến đầu')
        result.click()
        expect(active).to_have_attribute('data-message-id', 'm2')
        if mobile:
            ui('backBtn').click()
        ui('rows').locator('.hit-b').filter(has_text='trong tin cũ').click()
        expect(active).to_have_count(0)
        expect(ui('findCount')).to_have_text('Tin đã chọn nằm ngoài phần hội thoại đang hiển thị.')
        ui('findNext').click()
        expect(active).to_have_count(1)

        # A response arriving after navigation must not reopen search on a different bot.
        if mobile:
            ui('backBtn').click()
        fixture.delay = True
        ui('rows').locator('.hit-b').filter(has_text='Chuyến đầu').click()
        with page.expect_request('**/agents/bot-davin/messages'):
            page.keyboard.press('Escape')
            ui('input').focus()
            page.keyboard.press('Control+k')
            ui('workspaceQuery').fill('Davin')
            page.keyboard.press('Enter')
        assert fixture.held
        for request in fixture.held:
            request.fulfill(json=fixture.messages)
        expect(ui('threadName')).to_have_text('Davin')
        expect(ui('findBar')).not_to_be_visible()
        ui('input').focus()
        page.keyboard.press('Control+k')
        ui('workspaceQuery').fill('nhom bep')
        page.keyboard.press('Enter')
        expect(ui('threadName')).to_have_text('Nhóm bếp')
        ui('threadMore').click()
        expect(ui('tmFind')).to_be_visible()
        expect(ui('tmCloud')).not_to_be_visible()
        assert not errors, errors
        assert not fixture.writes, fixture.writes
        print(f'PASS {width}px {scheme}/{locale}: keyboard, loaded history, exact result, delayed response, cloud, draft', flush=True)
    finally:
        ctx.close()


def main():
    handler = functools.partial(Static, directory=str(ROOT / 'app/native/internal/web/assets'))
    with FixtureHTTPServer(('127.0.0.1', 0), handler) as server, sync_playwright() as playwright:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        chrome = os.environ.get('AURORA_TEST_CHROME')
        local = Path('C:/Program Files/Google/Chrome/Application/chrome.exe')
        launch = {'executable_path': chrome or str(local)} if chrome or local.exists() else {}
        engine = os.environ.get('AURORA_TEST_ENGINE', 'chromium')
        browser_type = {'chromium': playwright.chromium, 'webkit': playwright.webkit}[engine]
        with browser_type.launch(**(launch if engine == 'chromium' else {})) as browser:
            print(f'{engine} {browser.version}', flush=True)
            for width, locale, theme in [(1366, 'vi', 'light'), (768, 'zh-Hans', 'light'),
                                         (360, 'en', 'dark'), (320, 'zh-Hant', 'light')]:
                check(browser, f'http://127.0.0.1:{server.server_port}', width, locale, theme)


if __name__ == '__main__':
    main()
