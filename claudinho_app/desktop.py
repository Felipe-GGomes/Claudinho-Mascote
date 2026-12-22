"""desktop: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import json
import os
import sys
import threading
import time
from .constantes import CHEGADAS, CPU_ACABOU, CPU_COMECOU, DESKTOP_EXE, DESKTOP_IGNORAR, DIR, MODO_DESKTOP


# modo desktop -------------------------------------------------------------------------------
class MonitorDesktop:
    """Olha o app desktop do Claude no Windows: se está aberto, se está em foco e se está gastando
    processador (= gerando resposta). Quando começa e termina, manda para a fila os mesmos eventos
    que o Claude Code mandaria, então o boneco reage igual (notebook, "ufa! acabei!", sono)."""
    ARQ_DIA = os.path.join(DIR, 'claudinho.desktop.json')
    ARQ_HIST = os.path.join(DIR, 'claudinho.historico.json')

    def __init__(self):
        self.ligado = MODO_DESKTOP and sys.platform == 'win32'
        self.aberto = False
        self.cpu = 0.0
        self.trabalhando = False
        self.sessao_viva = False
        self.ult_foco = 0.0
        self.inicio = self.fim = 0.0
        self.alto = self.baixo = 0
        self.tempos = {}
        self.dia = self.carregar()
        if self.ligado:
            threading.Thread(target=self.rodar, daemon=True).start()

    def carregar(self):
        hoje = time.strftime('%Y-%m-%d')
        try:
            with open(self.ARQ_DIA, encoding='utf-8') as f:
                d = json.load(f)
            if d.get('dia') == hoje:
                return d
        except (OSError, ValueError):
            pass
        return {'dia': hoje, 'foco': 0, 'respostas': 0}

    def salvar(self):
        try:
            with open(self.ARQ_DIA, 'w', encoding='utf-8') as f:
                json.dump(self.dia, f)
        except OSError:
            pass
        # histórico: foco e respostas de cada dia (para a semana e a sequência de dias)
        h = self.historico()
        h[self.dia['dia']] = [round(self.dia['foco']), self.dia['respostas']]
        try:
            with open(self.ARQ_HIST, 'w', encoding='utf-8') as f:
                json.dump(dict(sorted(h.items())[-120:]), f)
        except OSError:
            pass

    def historico(self):
        try:
            with open(self.ARQ_HIST, encoding='utf-8') as f:
                return json.load(f)
        except (OSError, ValueError):
            return {}

    def semana(self):
        """Minutos de foco dos últimos 7 dias, terminando hoje."""
        from datetime import date, timedelta
        h = self.historico()
        h[self.dia['dia']] = [self.dia['foco'], self.dia['respostas']]
        hoje = date.today()
        return [round(h.get((hoje - timedelta(days=6 - i)).isoformat(), [0, 0])[0] / 60) for i in range(7)]

    def sequencia(self):
        """Dias seguidos usando o app (pelo menos 1 min de foco), contando hoje se já usou."""
        from datetime import date, timedelta
        h = self.historico()
        h[self.dia['dia']] = [self.dia['foco'], self.dia['respostas']]
        d = date.today()
        if h.get(d.isoformat(), [0])[0] < 60:
            d -= timedelta(days=1)
        n = 0
        while h.get(d.isoformat(), [0])[0] >= 60:
            n += 1
            d -= timedelta(days=1)
        return n

    def _api(self):
        import ctypes.wintypes as wt
        k = ctypes.WinDLL('kernel32', use_last_error=True)
        u = ctypes.WinDLL('user32', use_last_error=True)
        k.CreateToolhelp32Snapshot.restype = wt.HANDLE
        k.OpenProcess.restype = wt.HANDLE
        u.GetForegroundWindow.restype = wt.HWND

        class PE(ctypes.Structure):
            _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ProcessID', wt.DWORD),
                        ('th32DefaultHeapID', ctypes.c_size_t), ('th32ModuleID', wt.DWORD), ('cntThreads', wt.DWORD),
                        ('th32ParentProcessID', wt.DWORD), ('pcPriClassBase', ctypes.c_long), ('dwFlags', wt.DWORD),
                        ('szExeFile', ctypes.c_wchar * 260)]
        return k, u, PE, wt

    def processos(self, k, PE, wt):
        """{pid: tempo de CPU em segundos} dos claude.exe do app desktop."""
        out = {}
        snap = k.CreateToolhelp32Snapshot(2, 0)  # TH32CS_SNAPPROCESS
        if not snap or snap == ctypes.c_void_p(-1).value:
            return out
        try:
            pe = PE()
            pe.dwSize = ctypes.sizeof(PE)
            ok = k.Process32FirstW(snap, ctypes.byref(pe))
            while ok:
                if pe.szExeFile.lower() == DESKTOP_EXE:
                    h = k.OpenProcess(0x1000, False, pe.th32ProcessID)  # PROCESS_QUERY_LIMITED_INFORMATION
                    if h:
                        try:
                            buf = ctypes.create_unicode_buffer(1024)
                            n = wt.DWORD(1024)
                            caminho = buf.value if k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(n)) else ''
                            if not any(x.lower() in caminho.lower() for x in DESKTOP_IGNORAR):
                                c, e, kt, ut = (ctypes.c_ulonglong() for _ in range(4))
                                if k.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(kt), ctypes.byref(ut)):
                                    out[pe.th32ProcessID] = (kt.value + ut.value) / 1e7
                        finally:
                            k.CloseHandle(h)
                ok = k.Process32NextW(snap, ctypes.byref(pe))
        finally:
            k.CloseHandle(snap)
        return out

    def janela_em_foco(self, u, wt):
        hwnd = u.GetForegroundWindow()
        if not hwnd:
            return 0, ''
        pid = wt.DWORD(0)
        u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        buf = ctypes.create_unicode_buffer(256)
        u.GetWindowTextW(hwnd, buf, 256)
        return pid.value, buf.value

    def enviar(self, evento, titulo=''):
        CHEGADAS.put({'hook_event_name': evento, 'session_id': 'desktop', 'cwd': 'Claude Desktop',
                      'prompt': titulo or 'conversa no app'})

    def passo(self, tempos, pid_foco, txt_foco, agora, dt):
        """Uma leitura (1 por segundo). Separado do rodar() para dar para testar sem Windows."""
        if self.dia['dia'] != time.strftime('%Y-%m-%d'):
            self.dia = {'dia': time.strftime('%Y-%m-%d'), 'foco': 0, 'respostas': 0}
        self.aberto = bool(tempos)
        gasto = sum(t - self.tempos[pid] for pid, t in tempos.items() if pid in self.tempos)
        self.tempos = tempos
        self.cpu = max(0.0, gasto / max(dt, 0.001) * 100)
        if pid_foco in tempos:
            self.ult_foco = agora
            self.dia['foco'] += dt
            if txt_foco and txt_foco.strip().lower() != 'claude':
                self.titulo = txt_foco.strip()
        if not self.trabalhando:
            # só conta se o app esteve em foco há pouco (você acabou de mandar a mensagem)
            self.alto = self.alto + 1 if self.cpu >= CPU_COMECOU and agora - self.ult_foco < 120 else 0
            if self.alto >= 2:
                self.trabalhando, self.inicio, self.baixo, self.sessao_viva = True, agora, 0, True
                self.enviar('UserPromptSubmit', getattr(self, 'titulo', ''))
        else:
            self.baixo = self.baixo + 1 if self.cpu < CPU_ACABOU else 0
            if self.baixo >= 3 or not self.aberto or agora - self.inicio > 15 * 60:
                self.trabalhando, self.fim, self.alto = False, agora, 0
                self.dia['respostas'] += 1
                dur = agora - self.inicio
                self.dia['maior'] = max(self.dia.get('maior', 0), dur)
                self.dia['soma'] = self.dia.get('soma', 0) + dur
                self.enviar('Stop')
                self.salvar()
        # 10 min sem mexer no app: a conversa sai da lista (e depois de um tempo ele dorme)
        if self.sessao_viva and not self.trabalhando and agora - max(self.ult_foco, self.fim) > 600:
            self.sessao_viva = False
            self.enviar('SessionEnd')

    def rodar(self):
        try:
            k, u, PE, wt = self._api()
        except Exception:
            return
        ult = ult_salvo = time.time()
        while True:
            time.sleep(1)
            try:
                agora = time.time()
                dt, ult = agora - ult, agora
                pid, txt = self.janela_em_foco(u, wt)
                self.passo(self.processos(k, PE, wt), pid, txt, agora, dt)
                if agora - ult_salvo > 30:
                    ult_salvo = agora
                    self.salvar()
            except Exception:
                pass
