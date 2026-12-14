"""Launch the pinned JDT LS with all runtime data inside the EoG checkout."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

root = Path(__file__).resolve().parents[2]
server = root / '.tools' / 'jdtls-1.60.0'
try:
    Path.cwd().resolve().relative_to(root)
except ValueError:
    sys.exit('Run the Java language server from inside the EoG project.')
java = str(Path(os.environ['JAVA_HOME']) / 'bin' / 'java.exe') if os.environ.get('JAVA_HOME') else shutil.which('java')
if not java or not Path(java).is_file():
    sys.exit('Java was not found. Activate tools/toolchain/activate.ps1 first.')
launchers = list((server / 'plugins').glob('org.eclipse.equinox.launcher_*.jar'))
if len(launchers) != 1:
    sys.exit('JDT LS 1.60.0 launcher is missing or ambiguous.')
session = root / '.cache' / 'jdtls' / 'sessions' / uuid.uuid4().hex
for directory in ('config', 'data', 'tmp', 'home', 'appdata', 'localappdata'):
    (session / directory).mkdir(parents=True, exist_ok=True)
env = os.environ.copy()
for key, directory in (('HOME','home'), ('USERPROFILE','home'), ('APPDATA','appdata'), ('LOCALAPPDATA','localappdata'), ('TEMP','tmp'), ('TMP','tmp')):
    env[key] = str(session / directory)
env['GRADLE_USER_HOME'] = str(root / '.tools' / 'gradle')
args = [java, '-Duser.home='+str(session/'home'), '-Djava.io.tmpdir='+str(session/'tmp'),
        '-Declipse.application=org.eclipse.jdt.ls.core.id1', '-Dosgi.bundles.defaultStartLevel=4',
        '-Declipse.product=org.eclipse.jdt.ls.core.product', '-Dosgi.checkConfiguration=true',
        '-Dosgi.sharedConfiguration.area='+str(server/'config_win'), '-Dosgi.sharedConfiguration.area.readOnly=true',
        '-Dosgi.configuration.cascaded=true', '-Xmx1G', '--add-modules=ALL-SYSTEM',
        '--add-opens', 'java.base/java.util=ALL-UNNAMED', '--add-opens', 'java.base/java.lang=ALL-UNNAMED',
        '-jar', str(launchers[0]), '-configuration', str(session/'config'), '-data', str(session/'data')]
try:
    sys.exit(subprocess.call(args, cwd=Path.cwd(), env=env))
except OSError as exc:
    sys.exit('JDT LS failed to start: '+str(exc))
