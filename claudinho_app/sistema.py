"""sistema: parte do Claudinho (ver claudinho_app/__init__.py)."""
import ctypes
import os
import sys
from .constantes import DIR


PSS = os.path.join(DIR, 'claudinho.ps.json')  # comandos PowerShell salvos


SENHAS = os.path.join(DIR, 'claudinho.senhas.json')  # senhas (criptografadas pelo Windows)


SONS = os.path.join(DIR, 'sons')  # sons suaves, gerados na primeira vez


JIRA_ESQUEMA = 'https'  # só muda nos testes


JIRA_CADA = 10 * 60  # de quanto em quanto tempo olha os DEC


JIRA_JQL = 'project = {proj} AND assignee = currentUser() AND statusCategory != Done ORDER BY updated DESC'


LIMPAR_SENHA_S = 20  # a senha copiada some da área de transferência depois disso


# cesta de basquete: janela da cesta e onde fica o aro (coordenadas da janela)
CESTA_W, CESTA_H = 132, 150


ARO_Y, ARO_X0, ARO_X1, TABELA_X = 66, 28, 100, 104


def gerar_sons():
    """Sons curtinhos e macios (sino de seno com decaimento), gerados em vez de baixados: não
    dependem de internet nem de licença, e ficam bem mais baixos que os bipes do Windows."""
    import math
    import struct
    import wave
    taxa = 44100
    receitas = {  # lista de (frequência Hz, início s, duração s, volume)
        'suavez': [(659, 0.00, 0.35, 0.22), (988, 0.11, 0.55, 0.20)],
        'atencao': [(784, 0.00, 0.30, 0.20), (784, 0.20, 0.45, 0.20)],
        'erro': [(494, 0.00, 0.35, 0.20), (370, 0.15, 0.55, 0.20)],
        'cesta': [(523, 0.00, 0.2, 0.18), (659, 0.07, 0.2, 0.18), (784, 0.14, 0.2, 0.18), (1047, 0.21, 0.55, 0.20)],
        'ok': [(880, 0.00, 0.4, 0.18)],
    }
    os.makedirs(SONS, exist_ok=True)
    for nome, notas in receitas.items():
        arq = os.path.join(SONS, nome + '.wav')
        if os.path.exists(arq):
            continue
        total = max(i + d for _, i, d, _ in notas) + 0.05
        amostras = [0.0] * int(total * taxa)
        for freq, ini, dur, vol in notas:
            a = int(ini * taxa)
            for n in range(int(dur * taxa)):
                t = n / taxa
                ataque = min(1.0, t / 0.008)  # entra sem estalo
                queda = math.exp(-t * 7.0 / dur)  # some devagar, como um sininho
                v = (math.sin(2 * math.pi * freq * t) + 0.25 * math.sin(4 * math.pi * freq * t)) * ataque * queda * vol
                if a + n < len(amostras):
                    amostras[a + n] += v
        with wave.open(arq, 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(taxa)
            w.writeframes(b''.join(struct.pack('<h', int(max(-1.0, min(1.0, s)) * 32767)) for s in amostras))


def _blob(dados):
    class Blob(ctypes.Structure):
        _fields_ = [('cbData', ctypes.c_ulong), ('pbData', ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(dados, len(dados))
    return Blob, Blob(len(dados), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))), buf


def cifrar(texto):
    """Texto -> texto criptografado. No Windows usa a proteção de dados do próprio Windows (DPAPI):
    só abre com o seu usuário, neste PC. Fora do Windows não guarda (só em teste)."""
    import base64
    dados = texto.encode('utf-8')
    if sys.platform == 'win32':
        Blob, entra, _manter = _blob(dados)
        sai = Blob()
        cr, k32 = ctypes.windll.crypt32, ctypes.windll.kernel32
        k32.LocalFree.argtypes = [ctypes.c_void_p]
        if not cr.CryptProtectData(ctypes.byref(entra), 'Claudinho', None, None, None, 0, ctypes.byref(sai)):
            raise OSError('o Windows não conseguiu criptografar')
        try:
            bruto = ctypes.string_at(ctypes.cast(sai.pbData, ctypes.c_void_p), sai.cbData)
        finally:
            k32.LocalFree(ctypes.cast(sai.pbData, ctypes.c_void_p))
        return 'dpapi:' + base64.b64encode(bruto).decode()
    if os.environ.get('CLAUDINHO_TESTE'):
        return 'teste:' + base64.b64encode(dados).decode()
    raise OSError('criptografia só no Windows')


def decifrar(texto):
    import base64
    if texto.startswith('teste:') and os.environ.get('CLAUDINHO_TESTE'):
        return base64.b64decode(texto[6:]).decode('utf-8')
    if not texto.startswith('dpapi:') or sys.platform != 'win32':
        raise OSError('não consegui abrir (outro usuário ou outro PC?)')
    bruto = base64.b64decode(texto[6:])
    Blob, entra, _manter = _blob(bruto)
    sai = Blob()
    cr, k32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    k32.LocalFree.argtypes = [ctypes.c_void_p]
    if not cr.CryptUnprotectData(ctypes.byref(entra), None, None, None, None, 0, ctypes.byref(sai)):
        raise OSError('não consegui abrir (outro usuário ou outro PC?)')
    try:
        return ctypes.string_at(ctypes.cast(sai.pbData, ctypes.c_void_p), sai.cbData).decode('utf-8')
    finally:
        k32.LocalFree(ctypes.cast(sai.pbData, ctypes.c_void_p))


def achar_powershell():
    import shutil
    if sys.platform == 'win32':
        return shutil.which('powershell') or shutil.which('pwsh')
    return shutil.which('pwsh')


def rodar_ps(comando, limite=60):
    """Roda um comando PowerShell sem abrir janela, sem admin. Devolve (deu_certo, texto)."""
    import subprocess
    exe = achar_powershell()
    if not exe:
        return False, 'não achei o PowerShell neste PC'
    pre = '[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; '
    try:
        r = subprocess.run([exe, '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass', '-Command', pre + comando],
                           capture_output=True, timeout=limite, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000 if sys.platform == 'win32' else 0)
    except subprocess.TimeoutExpired:
        return False, f'passou de {limite} s e eu parei'
    except OSError as e:
        return False, f'não consegui rodar: {e}'
    saida = r.stdout.decode('utf-8', 'replace').strip()
    erro = r.stderr.decode('utf-8', 'replace').strip()
    if r.returncode != 0 or (erro and not saida):
        return False, (erro or saida or f'terminou com código {r.returncode}')
    return True, saida
