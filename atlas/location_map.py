"""Optional geographic view; atlas network restrictions remain unchanged."""
from .i18n import tr, number
from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWebEngineCore import QWebEnginePage,QWebEngineProfile,QWebEngineUrlRequestInterceptor
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication,QDialog,QLabel,QPushButton,QVBoxLayout

from .location_server import LocationServer
from .map_tiles import MapTileCache,USER_AGENT

class MapRequests(QWebEngineUrlRequestInterceptor):
    def __init__(self,parent=None):
        super().__init__(parent)
        self.contexts={}

    def allows(self,url):
        value=url.toString()
        if url.scheme() in ('about','data','blob'):return True
        return any(value.startswith(prefix) for prefix in tuple(self.contexts))

    def interceptRequest(self,info):
        if not self.allows(info.requestUrl()):
            info.block(True)


def map_profile():
    app=QApplication.instance()
    if not hasattr(app,'_bilderatlas_map_profile'):
        profile=QWebEngineProfile(app)
        profile.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.NoPersistentCookies)
        profile.cookieStore().setCookieFilter(lambda request:False)
        profile.setHttpUserAgent(USER_AGENT)
        requests=MapRequests(profile);profile.setUrlRequestInterceptor(requests)
        profile._requests=requests
        app._bilderatlas_map_profile=profile
    return app._bilderatlas_map_profile


class LocationPage(QWebEnginePage):
    def __init__(self,profile,server,parent):
        super().__init__(profile,parent)
        self.server=server

    def acceptNavigationRequest(self,url,navigation_type,is_main_frame):
        if url.toString().startswith(self.server.url) or url.toString()=='about:blank':return True
        if navigation_type==QWebEnginePage.NavigationType.NavigationTypeLinkClicked and url.toString() in (
                self.server.provider.license_url,'https://leafletjs.com/'):
            QDesktopServices.openUrl(url)
        return False


class LocationMapDialog(QDialog):
    def __init__(self,point,parent=None,provider=None,cache_dir=None,cache=None):
        super().__init__(parent)
        self.server=LocationServer(point,provider,cache or MapTileCache(cache_dir))
        self.setWindowTitle(tr('Aufnahmeort auf der Karte'))
        self.resize(1000,720)
        layout=QVBoxLayout(self)
        notice=QLabel(tr('Onlinekarte: Der Kartenanbieter erhält Ihre IP-Adresse und den angeforderten Kartenausschnitt. Fotos, Bildpfade und weitere Bildmetadaten bleiben lokal.'))
        notice.setWordWrap(True);layout.addWidget(notice)
        lat,lon=self.server.point
        label=QLabel(f"GPS: {number(lat, '.6f')}°, {number(lon, '.6f')}°");layout.addWidget(label)
        self.web=QWebEngineView(self)
        self.profile=map_profile()
        self.profile._requests.contexts[self.server.url]=self.server.provider
        self.page=LocationPage(self.profile,self.server,self.web)
        self.web.setPage(self.page)
        layout.addWidget(self.web,1)
        close=QPushButton(tr('Schließen'));close.clicked.connect(self.close);layout.addWidget(close)
        self.web.setUrl(QUrl(self.server.url))
        self.closed=False
        self.finished.connect(self.cleanup)

    def cleanup(self):
        if not self.closed:
            self.closed=True
            self.web.stop()
            self.profile._requests.contexts.pop(self.server.url,None)
            self.server.close()

    def closeEvent(self,event):
        self.cleanup()
        event.accept()
