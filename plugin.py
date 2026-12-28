"""
Huawei Inverter Extended python plugin for Domoticz
Original author: JWGracht
Upstream development: csutihu (V3.2)
Extended by: szelessav
Version: 1.3.0 (2026-12-28)
Sources: https://github.com/JWGracht/Domoticz-Huawei-Inverter
https://github.com/csutihu/Domoticz-plugin-for-Huawei-SUN2000-Inverter
"""
"""
<plugin key="Huawei_inverter_extended" name="Huawei Inverter Extended (modbus TCP/IP)" author="JWGracht, csutihu, Szelessav" version="1.3.0" wikilink="" externallink="https://github.com/szelessavalapitvany/Domoticz-Huawei-Inverter-Extended">
	<description>
		<h2>Huawei Inverter Extended </h2> Version: 1.3.0 (2026-12-28)<br/>
		Monitoring Huawei SUN2000 inverters using local Modbus TCP without cloud services.<br/>
		Huawei SUN2000 inverterek monitorozása helyi Modbus TCP használatával, felhőszolgáltatás nélkül.
		<br/><br/>
		Optional external Domoticz P1 smart meter and additional inverters for energy balance calculations.<br/>
		Opcionális külső Domoticz P1 okosmérő és további inverterek az energiaegyenleg számításához.
		<br/><br/>
		<h3>Setup and configuration / Beállítás és konfigurálás</h3>
		Enable Modbus TCP, enter the inverter IP address and configure optional P1 meter and additional inverter IDX values separated by commas.<br/>
		Engedélyezd a Modbus TCP kapcsolatot, add meg az inverter IP-címét és opcionálisan a P1 mérő és további inverterek vesszővel elválasztott IDX értékeit.
		<br/><br/>
		Copy FusionSolar ZIP or XLSX reports for this inverter into the import folder and set Data import to Yes to fill missing completed daily production records.<br/>
		Másold az ehhez az inverterhez tartozó FusionSolar ZIP vagy XLSX jelentéseket az import könyvtárba, majd válaszd az Adatimport Igen beállítást a hiányzó lezárt napi termelés pótlásához.
		<br/><br/>
		Supported: huawei-solar 2.4.0 or 2.4.5 with pymodbus 3.8.x; 2.5.0 with pymodbus 3.11.x.<br/>
		Támogatott: huawei-solar 2.4.0 vagy 2.4.5 pymodbus 3.8.x verzióval; 2.5.0 pymodbus 3.11.x verzióval.
		<br/><br/>
		Energy balances are calculated only for systems without active battery charge/discharge; battery operation is excluded.<br/>
		Az energiaegyenlegek akkumulátortöltés/kisütés nélkül érvényesek; az aktív akkumulátoros üzemet kizárjuk.
		<br/><br/>
		Original authors / Eredeti szerzők: JWGracht, csutihu. Extended by / Továbbfejlesztette: Szelessav.
	</description>
	<params>
		<param field="Address" label="Domoticz IP Address" width="200px" required="true" default="127.0.0.1"/>
		<param field="Port" label="Domoticz HTTP Port" width="60px" required="true" default="8080"/>
		<param field="Username" label="Domoticz Username" width="200px" required="false"/>
		<param field="Password" label="Domoticz Password" width="200px" required="false"/>
		<param field="Mode1" label="Inverter IP Address" width="200px" required="true"/>
		<param field="Mode2" label="Modbus TCP Port, Slave ID" width="120px" required="true" default="502,1"/>
		<param field="Mode3" label="P1 or additional inverter IDX(s), comma-separated" width="300px" required="false"/>
		<param field="Mode4" label="Data import / Adatimport" width="100px">
			<options>
				<option label="No / Nem" value="No" default="true"/>
				<option label="Yes / Igen" value="Yes"/>
			</options>
		</param>
		<param field="Mode5" label="Update cycle minutes / Frissítési ciklus perc" width="60px" required="true" default="1"/>
		<param field="Mode6" label="Logging Level" width="200px">
			<options>
				<option label="Normal" value="Normal" default="true"/>
				<option label="Verbose" value="Verbose"/>
				<option label="Debug - Python Only" value="2"/>
				<option label="Debug - Basic" value="62"/>
				<option label="Debug - Basic+Messages" value="126"/>
				<option label="Debug - Connections Only" value="16"/>
				<option label="Debug - Connections+Queue" value="144"/>
				<option label="Debug - All" value="-1"/>
			</options>
		</param>
	</params>
</plugin>
"""

import Domoticz
import asyncio
import traceback
import json
import math
import base64
import os
import re
import io
import zipfile
from decimal import Decimal, ROUND_HALF_UP
from xml.etree import ElementTree
from datetime import datetime, timedelta
from urllib import request, parse
from importlib.metadata import version, PackageNotFoundError
from huawei_solar import AsyncHuaweiSolar
from huawei_solar.exceptions import ConnectionException, ConnectionInterruptedException
from huawei_solar.bridge import _create as _create_bridge_from_client
from huawei_solar import register_names as rn

class TranslationLoader:

	def __init__(self, language="en"):
		language = str(language).strip().lower().replace("-", "_").split("_")[0]
		language = {"hungarian": "hu", "english": "en"}.get(language, language)
		if not re.fullmatch(r"[a-z]{2,3}", language):
			language = "en"
		self.translations = self.load_translations(language)
		if not self.translations and language != "en":
			self.translations = self.load_translations("en")

	def load_translations(self, language):
		file_path = os.path.join(Parameters["HomeFolder"], f"huawei_translate_{language}.json")
		try:
			with open(file_path, "r", encoding="utf-8") as file:
				data = json.load(file)
				if not isinstance(data, dict):
					raise ValueError("Invalid translation dictionary | Érvénytelen fordítási szótár")
				return data
		except (OSError, ValueError) as e:
			Domoticz.Debug(f"Error loading translation: {file_path}: {e} | Hiba a fordítás betöltésekor: {file_path}: {e}")
			return {}

	def t(self, text):
		return self.translations.get(text, text)


def bilingual(en, hu):
	return f"{en} | {hu}"


class BasePlugin:
	inverterserveraddress = "127.0.0.1"
	inverterserverport = "502"
	bridge = None
	heartbeat_counter = 0
	data_refresh_interval = 60

	async_loop = None
	ready = False
	CONNECT_TIMEOUT = 25  # seconds; worst-case cleanup adds up to 5s
	POLL_TIMEOUT = 40  # seconds; register names can result in multiple Modbus requests
	CLOSE_TIMEOUT = 5  # seconds

	# NEVER batch 32008..32010 alarms
	# with 32016..32019 PV strings: the 32011..32015 gap may be rejected by
	# some inverters as Modbus exception 0x02 (illegal data address).
	MEASUREMENT_REGISTERS = (
		rn.PV_01_VOLTAGE, rn.PV_02_VOLTAGE,
		rn.PHASE_A_VOLTAGE, rn.PHASE_B_VOLTAGE, rn.PHASE_C_VOLTAGE,
		rn.PV_01_CURRENT, rn.PV_02_CURRENT,
		rn.PHASE_A_CURRENT, rn.PHASE_B_CURRENT, rn.PHASE_C_CURRENT,
		rn.ACTIVE_POWER, rn.REACTIVE_POWER, rn.INPUT_POWER,
		rn.INTERNAL_TEMPERATURE, rn.ANTI_REVERSE_MODULE_1_TEMP,
		rn.INV_MODULE_A_TEMP, rn.INV_MODULE_B_TEMP, rn.INV_MODULE_C_TEMP,
		rn.EFFICIENCY, rn.DEVICE_STATUS, rn.FAULT_CODE,
	)
	ALARM_REGISTERS = (rn.ALARM_1, rn.ALARM_2, rn.ALARM_3)

	def __init__(self):
		# Same asyncio loop for every connection and reconnect in this instance.
		self.async_loop = asyncio.new_event_loop()
		self.bridge = None
		self.heartbeat_counter = 0
		self.ready = False
		self._alarm_fail_count = 0

	def createDevices(self):

		# Solar production | Napelemes termelés
		if 1 not in Devices:
			Domoticz.Device(Name=self.tl.t('Energy Meter'), Unit=1, Type=243, Subtype=29, DeviceID="huawei_1", Switchtype=4, Options={"EnergyMeterMode": "1"}, Used=1).Create()
			self.UpdateDevice(1, 0, '0;0')
			self.addfavorite(Devices[1].ID)

		# Inverter measurements | Inverter mérési adatok
		if 4 not in Devices:
			Domoticz.Device(Name=self.tl.t('Internal Temp'), Unit=4, Type=80, Subtype=5, DeviceID="huawei_4", Used=1).Create()
			self.UpdateDevice(4, 0, '0')
		if 5 not in Devices:
			Domoticz.Device(Name=self.tl.t('Input Power'), Unit=5, Type=248, Subtype=1, DeviceID="huawei_5", Used=1).Create()
			self.UpdateDevice(5, 0, '0')
		if 7 not in Devices:
			Domoticz.Device(Name=self.tl.t('Reactive Power'), Unit=7, Type=248, Subtype=1, DeviceID="huawei_7", Used=1).Create()
			self.UpdateDevice(7, 0, '0')
		if 8 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter Efficiency'), Unit=8, Type=243, Subtype=6, DeviceID="huawei_8", Used=1).Create()
			self.UpdateDevice(8, 0, '0')

		# AC phase voltage | AC fázisfeszültség
		if 9 not in Devices:
			Domoticz.Device(Name=self.tl.t('L1 Voltage'), Unit=9, Type=243, Subtype=8, DeviceID="huawei_9", Used=1).Create()
			self.UpdateDevice(9, 0, '0')
		if 10 not in Devices:
			Domoticz.Device(Name=self.tl.t('L2 Voltage'), Unit=10, Type=243, Subtype=8, DeviceID="huawei_10", Used=1).Create()
			self.UpdateDevice(10, 0, '0')
		if 11 not in Devices:
			Domoticz.Device(Name=self.tl.t('L3 Voltage'), Unit=11, Type=243, Subtype=8, DeviceID="huawei_11", Used=1).Create()
			self.UpdateDevice(11, 0, '0')

		# AC phase current | AC fázisáramerősség
		if 12 not in Devices:
			Domoticz.Device(Name=self.tl.t('L1 Current'), Unit=12, Type=243, Subtype=23, DeviceID="huawei_12", Used=1).Create()
			self.UpdateDevice(12, 0, '0')
		if 13 not in Devices:
			Domoticz.Device(Name=self.tl.t('L2 Current'), Unit=13, Type=243, Subtype=23, DeviceID="huawei_13", Used=1).Create()
			self.UpdateDevice(13, 0, '0')
		if 14 not in Devices:
			Domoticz.Device(Name=self.tl.t('L3 Current'), Unit=14, Type=243, Subtype=23, DeviceID="huawei_14", Used=1).Create()
			self.UpdateDevice(14, 0, '0')

		# PV voltage and current | PV feszültség és áramerősség
		if 15 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV1 Voltage'), Unit=15, Type=243, Subtype=8, DeviceID="huawei_15", Used=1).Create()
			self.UpdateDevice(15, 0, '0')
		if 16 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV2 Voltage'), Unit=16, Type=243, Subtype=8, DeviceID="huawei_16", Used=1).Create()
			self.UpdateDevice(16, 0, '0')
		if 17 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV1 Current'), Unit=17, Type=243, Subtype=23, DeviceID="huawei_17", Used=1).Create()
			self.UpdateDevice(17, 0, '0')
		if 18 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV2 Current'), Unit=18, Type=243, Subtype=23, DeviceID="huawei_18", Used=1).Create()
			self.UpdateDevice(18, 0, '0')

		# Additional temperatures | További hőmérsékletek
		if 19 not in Devices:
			Domoticz.Device(Name=self.tl.t('Anti Reverse Temp'), Unit=19, Type=80, Subtype=5, DeviceID="huawei_19", Used=1).Create()
			self.UpdateDevice(19, 0, '0')
		if 20 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter L1 Modul Temp'), Unit=20, Type=80, Subtype=5, DeviceID="huawei_20", Used=1).Create()
			self.UpdateDevice(20, 0, '0')
		if 21 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter L2 Modul Temp'), Unit=21, Type=80, Subtype=5, DeviceID="huawei_21", Used=1).Create()
			self.UpdateDevice(21, 0, '0')
		if 22 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter L3 Modul Temp'), Unit=22, Type=80, Subtype=5, DeviceID="huawei_22", Used=1).Create()
			self.UpdateDevice(22, 0, '0')

		# Inverter information and status | Inverter információk és állapot
		if 23 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter model'), Unit=23, Type=243, DeviceID="huawei_23", Subtype=19, Used=1).Create()
			self.UpdateDevice(23, 0, '-')
		if 24 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter serial number'), Unit=24, Type=243, DeviceID="huawei_24", Subtype=19, Used=1).Create()
			self.UpdateDevice(24, 0, '-')
		if 25 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter rated power'), Unit=25, Type=243, DeviceID="huawei_25", Subtype=31, Options={"Custom": "1;W"}, Used=1).Create()
			self.UpdateDevice(25, 0, '0')
		if 26 not in Devices:
			Domoticz.Device(Name=self.tl.t('Device Status'), Unit=26, Type=243, Subtype=19, DeviceID="huawei_26", Used=1).Create()
			self.UpdateDevice(26, 0, '-')
			self.addfavorite(Devices[26].ID)
		if 27 not in Devices:
			Domoticz.Device(Name=self.tl.t('Alert'), Unit=27, Type=243, Subtype=19, DeviceID="huawei_27", Used=1).Create()
			self.UpdateDevice(27, 0, '-')


		# Calculated energy measurements | Számított energetikai adatok
		if 36 not in Devices:
			Domoticz.Device(Name=self.tl.t('Self-consumption ratio'), Unit=36, Type=243, DeviceID="huawei_36", Subtype=31, Options={"Custom": "1;%"}, Used=1).Create()
			self.UpdateDevice(36, 0, '0')
			self.addfavorite(Devices[36].ID)
		if 37 not in Devices:
			Domoticz.Device(Name=self.tl.t('Self-sufficiency ratio'), Unit=37, Type=243, DeviceID="huawei_37", Subtype=31, Options={"Custom": "1;%"}, Used=1).Create()
			self.UpdateDevice(37, 0, '0')
			self.addfavorite(Devices[37].ID)

		# Periodic production from actual Domoticz history | Időszakos termelés a rendelkezésre álló Domoticz előzményekből
		if 42 not in Devices:
			Domoticz.Device(Name=self.tl.t('Monthly Energy'), Unit=42, Type=243, Subtype=31, DeviceID="huawei_42", Options={"Custom": "1;kWh"}, Used=1).Create()
			self.UpdateDevice(42, 0, '0')
		if 43 not in Devices:
			Domoticz.Device(Name=self.tl.t('Yearly Energy'), Unit=43, Type=243, Subtype=31, DeviceID="huawei_43", Options={"Custom": "1;kWh"}, Used=1).Create()
			self.UpdateDevice(43, 0, '0')

	def _run_async_task(self, coro, description="async operation", timeout=40, log_errors=True):
		description_hu = {"async operation": "Aszinkron művelet", "Data polling": "Adatlekérdezés", "Inverter identification": "Inverter azonosítása", "Inverter connection": "Inverterkapcsolat", "Connection close": "Kapcsolat lezárása"}.get(description, description)
		"""Execute one Modbus operation with an upper bound on blocking time."""
		if self.async_loop is None or self.async_loop.is_closed():
			raise RuntimeError(bilingual('Huawei asyncio event loop is unavailable', 'A Huawei asyncio eseményhurok nem érhető el'))
		try:
			return self.async_loop.run_until_complete(
				asyncio.wait_for(coro, timeout=timeout)
			)
		except Exception as e:
			# repr(): asyncio.TimeoutError and some connection errors have empty str().
			if log_errors:
				Domoticz.Error(bilingual(f'{description} failed: {type(e).__name__}: {e!r}', f"{description_hu} sikertelen: {type(e).__name__}: {e!r}"))
				Domoticz.Debug(bilingual("Traceback: " + traceback.format_exc(), "Hibakövetés: " + traceback.format_exc()))
			raise

	def _ensure_modbus_event_isolation(self):
		"""Fix huawei-solar 2.4/2.5 shared connected_event (class-level Event).

		In huawei_solar.modbus.ModbusConnectionMixin the 2.x library defines
		`connected_event = asyncio.Event()` at CLASS level. Once this Event
		becomes bound to a loop, reconnecting with another loop raises
		`Event ... is bound to a different event loop`.

		Patch TCP client initialization once in this Python interpreter so
		every new client gets its own event. This does not modify installed
		libraries or existing clients; it affects new TCP clients of this class.
		"""
		from huawei_solar.modbus import AsyncHuaweiSolarModbusTcpClient
		client_cls = AsyncHuaweiSolarModbusTcpClient
		if getattr(client_cls, "_domoticz_isolated_event_fix", False):
			return
		if not isinstance(getattr(client_cls, "connected_event", None), asyncio.Event):
			Domoticz.Debug(bilingual('Huawei Modbus class has no shared Event; no patch needed', "A Huawei Modbus osztálynak nincs megosztott eseménye; javítás nem szükséges"))
			return

		old_init = client_cls.__init__

		def isolated_event_init(self, *args, **kwargs):
			# Shadow the library's class-level Event for EACH new instance.
			self.connected_event = asyncio.Event()
			old_init(self, *args, **kwargs)

		client_cls.__init__ = isolated_event_init
		client_cls._domoticz_isolated_event_fix = True
		Domoticz.Log(bilingual('Huawei Modbus shared asyncio.Event workaround installed', "A Huawei Modbus megosztott asyncio.Event javítása telepítve"))

	def onStart(self):
		self.tl = TranslationLoader(Parameters.get("Language", "en"))
		self.createDevices()

		# Logging level | Naplózási szint
		try:
			debuglevel = int(Parameters["Mode6"])
		except (ValueError, TypeError):
			debuglevel = 0
		self.debug = debuglevel != 0
		Domoticz.Debugging(debuglevel)
		self.loglevel = "Verbose" if self.debug else Parameters.get("Mode6", "Normal")
		self.statussupported = True
		try:
			Domoticz.Status("Huawei Inverter Extended started | Huawei Inverter Extended elindult")
		except Exception:
			self.statussupported = False
		Domoticz.Log(bilingual("Huawei Inverter Extended started", "Huawei Inverter Extended elindult"))
		self.additional_power = 0
		self.battery_power = None
		self.battery_supported = False
		self.battery_checked = False
		self.period_counter = 0
		self.period_date = None
		self.standby_blocked = False
		self.inverter_info_ready = False
		self.inverter_data = {}
		self.meter_data = {}
		self.ready = False
		if self.async_loop is None or self.async_loop.is_closed():
			self.async_loop = asyncio.new_event_loop()
		self.bridge = None
		self.heartbeat_counter = 0
		self._alarm_fail_count = 0

		# Read configured target before any operation that could exit startup.
		# V3.0 exited on huawei-solar 2.5.0 BEFORE this step and heartbeats
		# attempted to use the default 127.0.0.1:502 instead of the inverter.
		self.inverterserveraddress = Parameters["Mode1"].strip()
		target = Parameters["Mode2"].split(",")
		self.inverterserverport = target[0].strip()
		if not self.inverterserveraddress:
			Domoticz.Error(bilingual('Inverter address is empty; disabling callbacks', "Az inverter címe üres; a visszahívások letiltva"))
			return
		try:
			port = int(self.inverterserverport)
			legacy_slave = Parameters.get("Mode4", "1").strip()
			if len(target) > 2:
				raise ValueError("Expected port,slave | Elvárt formátum: port,slave")
			self.slave_id = int(target[1].strip() if len(target) == 2 else (legacy_slave if legacy_slave.isdecimal() else "1"))
			if not 0 <= self.slave_id <= 247:
				raise ValueError(bilingual('Invalid Modbus slave ID', 'Érvénytelen Modbus slave ID'))
			if not 1 <= port <= 65535:
				raise ValueError(bilingual('port is outside the 1-65535 range', 'A port kívül esik az 1–65535 tartományon'))
		except ValueError as exc:
			Domoticz.Error(bilingual(f"Invalid Modbus TCP port or slave ID: {exc!r}; disabling callbacks", f"Érvénytelen Modbus TCP port vagy slave ID: {exc!r}; a visszahívások letiltva"))
			return

		try:
			hv = version("huawei-solar")
			pv = version("pymodbus")
		except PackageNotFoundError as exc:
			Domoticz.Error(bilingual(f'Required Python dependency is missing: {exc!r}', f"Hiányzó Python-függőség: {exc!r}"))
			return
		Domoticz.Log(bilingual(f'Python huawei-solar={hv}, pymodbus={pv}', f"Python-csomagok: huawei-solar={hv}, pymodbus={pv}"))
		if hv not in ("2.4.0", "2.4.5", "2.5.0"):
			Domoticz.Error(bilingual(f'Unsupported huawei-solar version {hv}; Supported: 2.4.0, 2.4.5 and 2.5.0. Heartbeats disabled until a compatible version is installed.', f"Nem támogatott huawei-solar verzió: {hv}; támogatott: 2.4.0, 2.4.5 és 2.5.0. Az időzített lekérdezések letiltva a megfelelő verzió telepítéséig."))
			return
		if hv in ("2.4.0", "2.4.5") and not pv.startswith("3.8."):
			Domoticz.Error(bilingual('huawei-solar 2.4.x requires pymodbus 3.8.x in this plugin', "A huawei-solar 2.4.x ebben a pluginban pymodbus 3.8.x verziót igényel"))
			return
		if hv == "2.5.0" and not pv.startswith("3.11."):
			Domoticz.Error(bilingual(f'huawei-solar 2.5.0 expects a compatible pymodbus 3.11.x series; found {pv}. Heartbeats disabled.', f"A huawei-solar 2.5.0 pymodbus 3.11.x verziót igényel; jelenlegi: {pv}. Az időzített lekérdezések letiltva."))
			return

		# Apply per-client asyncio.Event fix before opening a TCP client.
		try:
			self._ensure_modbus_event_isolation()
		except Exception as exc:
			Domoticz.Error(bilingual(f'Cannot install Huawei Modbus event isolation: {exc!r}', f"A Huawei Modbus eseményeinek elkülönítése sikertelen: {exc!r}"))
			return

		try:
			self.data_refresh_interval = int(Parameters["Mode5"].strip()) * 60
			if self.data_refresh_interval < 60:
				Domoticz.Error(bilingual('Data refresh interval cannot be less than 60 seconds. Using default 60 seconds.', "A frissítési idő nem lehet 60 másodpercnél rövidebb. Alapérték: 60 másodperc."))
				self.data_refresh_interval = 60
		except (ValueError, TypeError):
			Domoticz.Error(bilingual('Invalid data refresh interval. Using default 60 seconds.', "Érvénytelen frissítési idő. Alapérték: 60 másodperc."))
			self.data_refresh_interval = 60

		Domoticz.Log(bilingual(f'Modbus target: {self.inverterserveraddress}:{port}, slave={self.slave_id}', f"Modbus célcím: {self.inverterserveraddress}:{port}, slave={self.slave_id}"))
		Domoticz.Log(bilingual(f'Data Refresh Interval: {self.data_refresh_interval} seconds.', f"Adatfrissítési idő: {self.data_refresh_interval} másodperc."))
		# Start history import before normal inverter polling | Előzmények importálása a normál lekérdezés előtt
		requested = Parameters.get("Mode4") == "Yes"
		import_folder = os.path.join(Parameters["HomeFolder"], "import")
		try:
			os.makedirs(import_folder, exist_ok=True)
		except OSError as exc:
			if requested:
				Domoticz.Error("Import directory unavailable | Importkönyvtár nem érhető el: " + str(exc))
		if not self.importHistory(import_folder, requested):
			return
		if requested and self.import_completed:
			try:
				self.resetImportMode()
			except Exception as exc:
				Domoticz.Error("Import reset failed | Import visszaállítási hiba: " + str(exc))
		Domoticz.Heartbeat(30)
		self.ready = True
		self.bridge = self._connectInverter(self.isNight())



	def readImportFiles(self, folder):
		# Read XLSX/ZIP without extraction or external Python packages | XLSX/ZIP olvasása kibontás és külső Python-csomag nélkül
		ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
		headers = (("statisztikai idő", "statistical time"), ("inverter hozama (kwh)", "inverter yield (kwh)"), ("teljes hozam (kwh)", "total yield (kwh)"))
		records = {}
		today = datetime.now().date()
		limit = 20 * 1024 * 1024

		def read_xlsx(source):
			with zipfile.ZipFile(source) as book:
				for member in ("xl/worksheets/sheet1.xml", "xl/sharedStrings.xml"):
					if member in book.namelist() and book.getinfo(member).file_size > limit:
						raise ValueError("XLSX XML too large | Túl nagy XLSX XML")
				strings = []
				if "xl/sharedStrings.xml" in book.namelist():
					strings = ["".join(t.text or "" for t in item.iter(ns + "t")) for item in ElementTree.fromstring(book.read("xl/sharedStrings.xml"))]
				sheet = ElementTree.fromstring(book.read("xl/worksheets/sheet1.xml"))
				columns = None
				for row in sheet.iter(ns + "row"):
					cells = {}
					for cell in row.findall(ns + "c"):
						col = re.sub(r"[0-9]+$", "", cell.get("r", ""))
						if cell.get("t") == "inlineStr":
							value = "".join(t.text or "" for t in cell.iter(ns + "t"))
						else:
							value = cell.findtext(ns + "v", "")
							if cell.get("t") == "s" and value:
								value = strings[int(value)]
						cells[col] = value.strip()
					if columns is None:
						found = [next((col for col, value in cells.items() if " ".join(value.lower().split()) in names), None) for names in headers]
						if all(found):
							columns = found
						continue
					day, production, counter = (cells.get(col, "") for col in columns)
					if not day or production in ("", "-", "--") or counter in ("", "-", "--"):
						continue
					date = datetime.strptime(day, "%Y-%m-%d").date()
					if date >= today:
						continue
					energy = Decimal(production.replace(",", "."))
					total = Decimal(counter.replace(",", "."))
					if not energy.is_finite() or not total.is_finite() or energy < 0 or total < energy:
						raise ValueError("Invalid daily energy | Érvénytelen napi energia: " + day)
					values = (int((total * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP)), int((energy * 1000).quantize(Decimal("1"), rounding=ROUND_HALF_UP)))
					if day in records and records[day] != values:
						raise ValueError("Conflicting export records | Eltérő exportadatok: " + day)
					records[day] = values
				if columns is None:
					raise ValueError("Missing FusionSolar report headers | Hiányzó FusionSolar jelentésfejléc")

		for filename in sorted(os.listdir(folder)):
			path = os.path.join(folder, filename)
			if not os.path.isfile(path) or not filename.lower().endswith((".zip", ".xlsx")):
				continue
			try:
				if filename.lower().endswith(".xlsx"):
					if os.path.getsize(path) > limit:
						raise ValueError("XLSX too large | Túl nagy XLSX")
					read_xlsx(path)
				else:
					with zipfile.ZipFile(path) as archive:
						for member in archive.infolist():
							if not member.is_dir() and member.filename.lower().endswith(".xlsx") and not os.path.basename(member.filename).startswith(("~$", "._")):
								if member.file_size > limit:
									raise ValueError("XLSX too large | Túl nagy XLSX")
								read_xlsx(io.BytesIO(archive.read(member)))
			except Exception as exc:
				raise ValueError(filename + ": " + str(exc)) from exc
		return records

	def importHistory(self, folder, requested):
		# Return False only if normal measurement mode cannot be guaranteed | Csak bizonytalan normál mérési mód esetén térünk vissza False értékkel
		self.import_completed = False
		device = Devices[1]
		idx = int(device.ID)
		options = dict(device.Options)
		if not requested and str(options.get("AddDBLogEntry", "false")).lower() != "true":
			return True
		data = DomoticzAPI("type=command&param=getdevices&rid=" + str(idx))
		if not data or not data.get("result") or str(data["result"][0].get("idx")) != str(idx) or str(data["result"][0].get("Used")).lower() not in ("1", "true"):
			Domoticz.Error("Import requires an enabled production device | Az importhoz aktív termelési eszköz szükséges")
			return str(options.get("AddDBLogEntry", "false")).lower() != "true"
		metadata = data["result"][0]
		normal_options = dict(options)
		normal_options["AddDBLogEntry"] = "false"
		if str(normal_options.get("EnergyMeterMode")) != "1":
			Domoticz.Error("Import requires calculated energy meter mode | Az importhoz önszámláló energiamérő szükséges")
			return str(options.get("AddDBLogEntry", "false")).lower() != "true"

		def set_history_mode(enabled):
			current_options = dict(normal_options)
			current_options["AddDBLogEntry"] = "true" if enabled else "false"
			encoded = base64.b64encode(";".join(f"{key}:{value}" for key, value in current_options.items()).encode("utf-8")).decode("ascii")
			result = DomoticzAPI({"type": "command", "param": "setused", "idx": idx, "used": "true", "name": metadata["Name"], "description": metadata.get("Description", ""), "switchtype": metadata.get("SwitchTypeVal", 4), "customimage": metadata.get("CustomImage", 0), "options": encoded})
			return bool(result and result.get("status") == "OK")

		def read_history(year):
			result = DomoticzAPI("type=command&param=graph&sensor=counter&range=year&actyear={}&idx={}".format(year, idx))
			if not result or result.get("title") != "Graph counter year" or not isinstance(result.get("result", []), list):
				raise ValueError("History unavailable | Az előzmények nem elérhetők: " + str(year))
			return {row["d"]: row for row in result.get("result", []) if len(row["d"]) == 10 and row["d"].startswith(str(year) + "-")}

		# Recover a temporary import flag from an interrupted run | Megszakadt import ideiglenes jelzőjének visszaállítása
		if str(options.get("AddDBLogEntry", "false")).lower() == "true" and not set_history_mode(False):
			Domoticz.Error("Cannot restore normal meter mode, polling disabled | A normál mérési mód nem állítható vissza, lekérdezés letiltva")
			return False
		if not requested:
			return True
		restored = True
		written = {}
		try:
			records = self.readImportFiles(folder)
			if not records:
				Domoticz.Log("No importable records | Nincs importálható adat")
				self.import_completed = True
				return True
			years = sorted({int(day[:4]) for day in records})
			existing = {year: read_history(year) for year in years}
			pending = {day: values for day, values in records.items() if day not in existing[int(day[:4])]}
			Domoticz.Log("Import: {} source days, {} existing, {} missing | Import: {} forrásnap, {} meglévő, {} hiányzó".format(len(records), len(records)-len(pending), len(pending), len(records), len(records)-len(pending), len(pending)))
			if not pending:
				self.import_completed = True
				return True
			# Historical API writes only completed missing days | Csak lezárt, hiányzó napok írása a történeti API-val
			restored = False
			try:
				if not set_history_mode(True):
					raise ValueError("Cannot enable history mode | A történeti mód nem engedélyezhető")
				for year in years:
					# Re-read immediately before writing this year | Év írása előtt ismételt ellenőrzés
					current = read_history(year)
					for day, (counter, energy) in sorted(pending.items()):
						if int(day[:4]) != year or day in current:
							continue
						result = DomoticzAPI("type=command&param=udevice&idx={}&nvalue=0&svalue={};{};{}".format(idx, counter, energy, day))
						if not result:
							raise ValueError("History write failed | Történeti írás sikertelen: " + day)
						written[day] = energy
						if len(written) == 1:
							check = read_history(year).get(day, {})
							value = float(check.get("v", "nan"))
							if not math.isfinite(value) or abs(value * 1000 - energy) > 0.5:
								raise ValueError("First import verification failed | Első importbejegyzés ellenőrzése sikertelen: " + day)
			finally:
				restored = set_history_mode(False)
			if restored:
				for year in years:
					check = read_history(year)
					for day, energy in written.items():
						if int(day[:4]) == year:
							value = float(check.get(day, {}).get("v", "nan"))
							if not math.isfinite(value) or abs(value * 1000 - energy) > 0.5:
								raise ValueError("Import verification failed | Import ellenőrzése sikertelen: " + day)
				self.import_completed = True
				Domoticz.Log("Import complete: {} days | Import kész: {} nap".format(len(written), len(written)))
		except Exception as exc:
			Domoticz.Error("Import failed | Importálási hiba: " + str(exc))
		if not restored:
			Domoticz.Error("Cannot restore normal meter mode, polling disabled | A normál mérési mód nem állítható vissza, lekérdezés letiltva")
		return restored

	def resetImportMode(self):
		# Asynchronous reset, as in HomeWizard | Aszinkron visszaállítás, mint a HomeWizard pluginban
		data = DomoticzAPI("type=command&param=gethardware")
		hardware = next((row for row in (data or {}).get("result", []) if str(row["idx"]) == str(Parameters["HardwareID"])), None)
		if hardware is None:
			Domoticz.Error("Cannot reset import setting | Az importbeállítás nem állítható vissza")
			return
		params = {"type": "command", "param": "updatehardware", "idx": hardware["idx"], "htype": hardware["Type"], "name": hardware["Name"], "enabled": hardware["Enabled"], "address": hardware["Address"], "port": hardware["Port"], "serialport": hardware["SerialPort"], "username": Parameters["Username"], "password": Parameters["Password"], "extra": hardware["Extra"], "datatimeout": hardware["DataTimeout"], "loglevel": hardware["LogLevel"], "Mode1": hardware["Mode1"], "Mode2": "{},{}".format(self.inverterserverport, self.slave_id), "Mode3": hardware["Mode3"], "Mode4": "No", "Mode5": hardware["Mode5"], "Mode6": hardware["Mode6"]}
		self.importResetURL = "/json.htm?" + parse.urlencode(params)
		self.importResetConnection = Domoticz.Connection(Name="ImportReset", Transport="TCP/IP", Protocol="HTTP", Address=Parameters["Address"], Port=str(Parameters["Port"]))
		self.importResetConnection.Connect()

	def onConnect(self, Connection, Status, Description):
		if Connection.Name != "ImportReset":
			return
		if Status != 0:
			Domoticz.Error("Import reset connection failed | Import visszaállítási kapcsolat sikertelen: " + str(Description))
			return
		headers = {"Accept": "application/json"}
		if Parameters.get("Username"):
			headers["Authorization"] = "Basic " + base64.b64encode((Parameters["Username"] + ":" + Parameters["Password"]).encode()).decode("ascii")
		Connection.Send({"Verb": "GET", "URL": self.importResetURL, "Headers": headers})


	def addfavorite(self, deviceidx):
		DomoticzAPI("idx={}&isfavorite=1&param=makefavorite&type=command".format(deviceidx))

	def UpdateDevice(self, Unit, nValue, sValue):
		if Unit in Devices:
			Domoticz.Debug(f"Update Unit: {Unit} | Eszköz frissítése: {Unit}; nValue={nValue}; sValue={sValue}")
			Devices[Unit].Update(nValue=nValue, sValue=str(sValue), TimedOut=0)


	def WriteLog(self, message, level="Normal"):
		if level == "Status" or (level == "Verbose" and self.loglevel == "Verbose"):
			if self.statussupported:
				Domoticz.Status(message)
			else:
				Domoticz.Log(message)
		elif level == "Normal":
			Domoticz.Log(message)

	@staticmethod
	def _power_watts(value):
		# Convert declared W/kW units without guessing | W/kW mértékegységek kezelése találgatás nélkül
		match = re.fullmatch(r"\s*([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+))\s*([a-zA-Z]*)\s*", str(value))
		if not match:
			raise ValueError(bilingual("Invalid power value: " + str(value), "Érvénytelen teljesítmény: " + str(value)))
		num = float(match.group(1).replace(",", "."))
		if not math.isfinite(num):
			raise ValueError("Invalid power | Érvénytelen teljesítmény")
		unit = match.group(2).lower()
		if unit in ("", "w", "watt", "watts"):
			return num
		if unit in ("kw", "kilowatt", "kilowatts"):
			return num * 1000
		raise ValueError(bilingual("Unsupported power unit: " + unit, "Nem támogatott teljesítményegység: " + unit))

	def readP1Meter(self):
		# Read only the values needed for the balance | Csak az energiamérleghez szükséges adatok lekérdezése
		self.meter_data = {}
		self.additional_power = 0
		meter = None
		valid = True
		seen = set()
		own = {int(device.ID) for device in Devices.values()}
		for item in Parameters.get("Mode3", "").split(","):
			item = item.strip()
			if not item:
				continue
			try:
				idx = int(item)
				if idx <= 0:
					raise ValueError("Invalid IDX | Érvénytelen IDX")
				if idx in seen or idx in own:
					continue
				seen.add(idx)
				payload = DomoticzAPI("type=command&param=getdevices&rid=" + str(idx))
				if not payload or not payload.get("result"):
					raise ValueError("Device unavailable | Az eszköz nem elérhető")
				device = payload["result"][0]
				if str(device.get("idx")) != str(idx):
					raise ValueError("IDX mismatch | IDX eltérés")
				if any(str(device.get(key, False)).lower() in ("true", "1") for key in ("HaveTimeout", "HardwareDisabled")):
					raise ValueError("Device timed out or disabled | Eszköz időtúllépés vagy letiltás")
				if all(key in device for key in ("Usage", "UsageDeliv", "Counter", "CounterDeliv")):
					if meter is not None:
						raise ValueError("Multiple P1 meters | Több P1 mérő")
					meter = {"import_power": max(0, self._power_watts(device["Usage"])), "export_power": max(0, self._power_watts(device["UsageDeliv"]))}
				elif "Usage" in device and ("CounterToday" in device or "Counter" in device) and "UsageDeliv" not in device and "CounterDeliv" not in device:
					self.additional_power += max(0, self._power_watts(device["Usage"]))
				else:
					raise ValueError("Unsupported device fields | Nem támogatott eszközmezők")
			except (ValueError, KeyError, TypeError, IndexError, OverflowError) as exc:
				valid = False
				Domoticz.Error("External IDX {} | Külső IDX {}: {}".format(item, item, exc))
		if not valid:
			return
		# No P1 configured | Nincs P1 mérő beállítva
		if meter is None:
			self.UpdateDevice(36, 0, 0)
			self.UpdateDevice(37, 0, 0)
			return
		self.meter_data = meter
		self.WriteLog("P1 data | P1 adatok: " + str(meter) + "; Additional power (W) | További termelés (W): " + str(self.additional_power), "Verbose")

	def calculateEnergy(self):
		if not self.inverter_data or not self.meter_data:
			return
		# Battery-free balance only | Csak akkumulátor nélküli energiamérleg
		if (self.battery_supported and self.battery_power is None) or (self.battery_power is not None and abs(self.battery_power) > 1):
			return
		production = max(0, self.inverter_data["power"]) + self.additional_power
		import_power = self.meter_data["import_power"]
		export_power = self.meter_data["export_power"]
		consumption = max(0, production + import_power - export_power)
		self_consumption = max(0, production - export_power)
		if not all(math.isfinite(value) for value in (production, consumption, self_consumption)):
			return
		self_consumption_ratio = min(100, self_consumption / production * 100) if production > 0 else 0
		self_sufficiency_ratio = min(100, self_consumption / consumption * 100) if consumption > 0 else 0
		self.UpdateDevice(36, 0, round(self_consumption_ratio, 1))
		self.UpdateDevice(37, 0, round(self_sufficiency_ratio, 1))

	def readBatteryPower(self):
		# Battery telemetry is optional; failed register reads must not stop PV polling.
		# Akkumulátoradat opcionális; lekérdezési hibája nem állíthatja le a PV-adatokat.
		if self.battery_checked and not self.battery_supported:
			return
		name = getattr(rn, "STORAGE_CHARGE_DISCHARGE_POWER", None)
		if not name:
			self.battery_checked = True
			return
		try:
			async def read_battery():
				return await self.bridge.client.get(name, self.slave_id)
			value = self._run_async_task(read_battery(), "Battery polling", timeout=5, log_errors=False)
			self.battery_power = float(value.value)
			self.battery_supported = True
			self.battery_checked = True
		except Exception:
			# Unsupported storage register is normal on battery-free equipment.
			# Az akkumulátor nélküli berendezésen hiányzó regiszter nem kommunikációs hiba.
			self.battery_power = None
			self.battery_checked = True

	def updateProductionPeriods(self):
		# Sum available daily history; gaps are permitted | Meglévő napi előzmények összeadása, hiányzó napok megengedettek
		try:
			idx = Devices[1].ID
			now = datetime.now().date()
			payload = DomoticzAPI("type=command&param=graph&sensor=counter&range=year&actyear={}&idx={}".format(now.year, idx))
			if payload is None:
				return
			totals = {"month": 0.0, "year": 0.0}
			for entry in payload.get("result", []):
				try:
					day = datetime.strptime(str(entry["d"])[:10], "%Y-%m-%d").date()
					if day.year != now.year or day > now:
						continue
					# The counter graph's daily v is already in kWh.
					value = float(str(entry["v"] if "v" in entry else entry["v1"]).replace(",", "."))
					if not math.isfinite(value) or value < 0:
						continue
					totals["year"] += value
					if day.month == now.month:
						totals["month"] += value
				except (KeyError, ValueError, TypeError):
					continue
			self.UpdateDevice(42, 0, round(totals["month"], 3))
			self.UpdateDevice(43, 0, round(totals["year"], 3))
			self.period_date = now
		except Exception as exc:
			Domoticz.Debug(bilingual("Production history unavailable: ", "Termelési előzmények nem elérhetők: ") + str(exc))

	def findInverter(self):
		if self.inverter_info_ready:
			for unit in (23, 24, 25):
				if unit in Devices:
					self.UpdateDevice(unit, Devices[unit].nValue, Devices[unit].sValue)
			return
		try:
			async def read_info():
				return await self.bridge.batch_update([rn.MODEL_NAME, rn.SERIAL_NUMBER, rn.RATED_POWER])
			info = self._run_async_task(read_info(), "Inverter identification", timeout=10)
			for unit, register in ((23, rn.MODEL_NAME), (24, rn.SERIAL_NUMBER), (25, rn.RATED_POWER)):
				self.UpdateDevice(unit, 0, str(info[register].value).replace("\x00", "").strip())
			self.inverter_info_ready = True
		except Exception as exc:
			Domoticz.Debug(bilingual('Inverter identification failed: ' + str(exc), "Az inverter azonosítása sikertelen: " + str(exc)))

	def onStop(self):
		self.ready = False
		Domoticz.Log(bilingual('onStop called', "Leállítás elindítva"))
		self._closeConnection()
		if self.async_loop is not None and not self.async_loop.is_closed():
			try:
				pending = asyncio.all_tasks(self.async_loop)
				for task in pending:
					task.cancel()
				if pending:
					self.async_loop.run_until_complete(
						asyncio.gather(*pending, return_exceptions=True)
					)
				self.async_loop.run_until_complete(self.async_loop.shutdown_asyncgens())
			except Exception as exc:
				Domoticz.Error(bilingual(f'Error draining asyncio tasks: {exc!r}', f"Hiba az asyncio feladatok lezárásakor: {exc!r}"))
			finally:
				self.async_loop.close()
				Domoticz.Log(bilingual('Async loop closed on stop', "Az aszinkron eseményhurok lezárva"))

	async def _poll_measurements_and_alarms(self):
		"""Read measurement data independently of alarm registers.

		A huawei-solar 2.x batch_update combines nearby register ranges,
		including gaps. Asking for all values in one batch can create
		FC03(32008,12), spanning the non-universally-readable 32011..32015
		addresses. Split those batches so a rejected alarm block does not
		suppress valid production and energy readings.
		"""
		try:
			readings = await self.bridge.batch_update(list(self.MEASUREMENT_REGISTERS))
		except Exception as exc:
			# Retry only proven unsupported register-address errors, never a transport failure.
			# Csak igazolt regisztercím-hiba esetén próbálkozunk, hálózati hibánál nem.
			message = str(exc).lower()
			if not any(token in message for token in ("illegal data address", "illegal address", "exception code 2", "exceptionresponse(2")):
				raise
			readings = {}
			optional = {rn.PV_02_VOLTAGE, rn.PV_02_CURRENT, rn.PHASE_B_VOLTAGE, rn.PHASE_C_VOLTAGE, rn.PHASE_B_CURRENT, rn.PHASE_C_CURRENT, rn.ANTI_REVERSE_MODULE_1_TEMP, rn.INV_MODULE_B_TEMP, rn.INV_MODULE_C_TEMP}
			for name in self.MEASUREMENT_REGISTERS:
				try:
					readings[name] = await asyncio.wait_for(self.bridge.client.get(name, self.slave_id), timeout=3)
				except Exception as one_exc:
					if name not in optional or not any(token in str(one_exc).lower() for token in ("illegal data address", "illegal address", "exception code 2", "exceptionresponse(2")):
						raise
					from types import SimpleNamespace
					readings[name] = SimpleNamespace(value=0)
					Domoticz.Debug(bilingual("Unsupported inverter register zeroed: ", "Nem támogatott inverterregiszter nullázva: ") + str(name))
		for name in (rn.PV_02_VOLTAGE, rn.PV_02_CURRENT, rn.PHASE_B_VOLTAGE, rn.PHASE_C_VOLTAGE, rn.PHASE_B_CURRENT, rn.PHASE_C_CURRENT, rn.ANTI_REVERSE_MODULE_1_TEMP, rn.INV_MODULE_B_TEMP, rn.INV_MODULE_C_TEMP):
			if name in readings and readings[name].value is None:
				from types import SimpleNamespace
				readings[name] = SimpleNamespace(value=0)
		alarm_readings = {}
		failed = []
		try:
			alarm_readings = await asyncio.wait_for(
				self.bridge.batch_update(list(self.ALARM_REGISTERS)),
				timeout=8,
			)
		except Exception as exc:
			# Rare fallback: one unavailable alarm register should not
			# prevent the others from being read. All operations remain
			# serialized on the SAME event loop and bridge.
			Domoticz.Debug(bilingual(f'Alarm group read failed; trying separate registers: {type(exc).__name__}: {exc!r}', f"A riasztáscsoport lekérdezése sikertelen; regiszterenkénti próbálkozás: {type(exc).__name__}: {exc!r}"))
			for name in self.ALARM_REGISTERS:
				try:
					one = await asyncio.wait_for(
						self.bridge.batch_update([name]), timeout=4
					)
					alarm_readings.update(one)
				except Exception as one_exc:
					failed.append(f"{name}: {type(one_exc).__name__}: {one_exc!r}")

		missing = [name for name in self.ALARM_REGISTERS if name not in alarm_readings]
		alarms_complete = not missing
		if not alarms_complete:
			self._alarm_fail_count += 1
			if self._alarm_fail_count == 1 or self._alarm_fail_count % 10 == 0:
				Domoticz.Error(bilingual(f"Alarm reading incomplete: missing {', '.join(missing)}; production data will still update. " + ('; '.join(failed) if failed else ''), f"Hiányos riasztási adatok: hiányzik {', '.join(missing)}; a termelési adatok továbbra is frissülnek. " + ("; ".join(failed) if failed else "")))
		elif self._alarm_fail_count:
			Domoticz.Log(bilingual('Alarm readings recovered.', "A riasztások lekérdezése helyreállt."))
			self._alarm_fail_count = 0

		readings.update(alarm_readings)
		return readings, alarms_complete

	def isNight(self):
		# A measured standby from this night is required | Az adott éjszakához tartozó mért készenlét szükséges
		if self.standby_blocked or 26 not in Devices:
			return None
		match = re.fullmatch(r"Standby: no irradiation \| Nincs besugárzás \[([^]]+)\]", Devices[26].sValue)
		if not match:
			return None
		try:
			observed = datetime.fromisoformat(match.group(1))
			data = DomoticzAPI("type=command&param=getSunRiseSet")
			if not data:
				return None
			now = datetime.now()
			sunrise = datetime.strptime(data["Sunrise"], "%H:%M").time()
			sunset = datetime.strptime(data["Sunset"], "%H:%M").time()
			if not sunrise < sunset or sunrise <= now.time() < sunset:
				return None
			start = datetime.combine(now.date(), sunset)
			if now.time() < sunrise:
				start -= timedelta(days=1)
			# Accept standby shortly before sunset; never extend to a second night without a measurement.
			# Napnyugta előtti készenlét is elfogadható; mérés nélkül nem vihető át a következő éjszakára.
			if start - timedelta(hours=1) <= observed <= now:
				return observed
		except (KeyError, ValueError, TypeError):
			pass
		return None

	def inverterUnavailable(self, observed):
		# Domoticz calculates energy from power | A Domoticz számolja az energiát a teljesítményből
		if observed is None:
			return
		self.UpdateDevice(1, 0, "0;0")
		for unit in (5, 7, 12, 13, 14, 17, 18):
			self.UpdateDevice(unit, 0, 0)
		# Preserve last known values, including the original standby timestamp | Az utolsó értékek és a készenlét eredeti időpontjának megőrzése
		for unit in (4, 8, 9, 10, 11, 15, 16, 19, 20, 21, 22, 23, 24, 25, 26, 27):
			if unit in Devices:
				self.UpdateDevice(unit, Devices[unit].nValue, Devices[unit].sValue)
		today = datetime.now().date()
		self.inverter_data = {"power": 0}
		self.period_counter += 1
		if self.period_date != today or self.period_counter % max(1, 600 // self.data_refresh_interval) == 0:
			self.updateProductionPeriods()
		self.calculateEnergy()

	def onHeartbeat(self):
		if not self.ready:
			return
		Domoticz.Debug(bilingual('onHeartbeat called', "Időzített visszahívás elindult"))

		self.heartbeat_counter += 1
		if self.heartbeat_counter * 30 >= self.data_refresh_interval:
			self.heartbeat_counter = 0

			self.inverter_data = {}
			self.readP1Meter()
			night = self.isNight()
			if self.bridge is None:
				self.bridge = self._connectInverter(night)
				if self.bridge is None:
					if self.standby_connection_failure:
						self.inverterUnavailable(night)
					return
			if getattr(getattr(self.bridge, "battery_type", None), "name", "") not in ("", "NONE"):
				night = None
				self.standby_blocked = True

			# The alarm block 32008..32010 is physically separate from PV
			# 32016..32019; never allow batch_update to merge over the gap.
			polling = True
			try:
				Domoticz.Debug(bilingual('Data fetch started (measurement and alarm groups)...', "Adatlekérdezés elindult (mérési és riasztási csoportok)..."))
				result, alarms_complete = self._run_async_task(
					self._poll_measurements_and_alarms(),
					"Data polling",
					timeout=self.POLL_TIMEOUT, log_errors=False,
				)
				polling = False
				Domoticz.Debug(bilingual('Data fetch successful. Alarm status: ' + ('complete' if alarms_complete else 'unavailable/incomplete'), "Sikeres adatlekérdezés. Riasztási állapot: " + ("teljes" if alarms_complete else "nem elérhető/hiányos")))

				# --- ADATOK KINYERÉSE ÉS FRISSÍTÉSE (RÖVIDÍTVE) ---
				pv_01_voltage = result['pv_01_voltage'].value
				pv_02_voltage = result['pv_02_voltage'].value
				pv_01_current = result['pv_01_current'].value
				pv_02_current = result['pv_02_current'].value
				input_power = result['input_power'].value
				phase_A_voltage = result['phase_A_voltage'].value
				phase_B_voltage = result['phase_B_voltage'].value
				phase_C_voltage = result['phase_C_voltage'].value
				phase_A_current = result['phase_A_current'].value
				phase_B_current = result['phase_B_current'].value
				phase_C_current = result['phase_C_current'].value
				if abs(float(phase_B_voltage)) < 1 and abs(float(phase_B_current)) < 0.1:
					phase_B_voltage, phase_B_current = 0, 0
				if abs(float(phase_C_voltage)) < 1 and abs(float(phase_C_current)) < 0.1:
					phase_C_voltage, phase_C_current = 0, 0
				active_power = result['active_power'].value
				reactive_power = result['reactive_power'].value
				efficiency = result['efficiency'].value
				internal_temperature = result['internal_temperature'].value
				anti_reverse_module_1_temp = result['anti_reverse_module_1_temp'].value
				inv_module_a_temp = result['inv_module_a_temp'].value
				inv_module_b_temp = result['inv_module_b_temp'].value
				inv_module_c_temp = result['inv_module_c_temp'].value
				device_status = result['device_status'].value
				fault_code = result['fault_code'].value
				if alarms_complete:
					alarm_1 = result['alarm_1'].value
					alarm_2 = result['alarm_2'].value
					alarm_3 = result['alarm_3'].value
					alert_svalue = (
						bilingual(f"Fault code:{fault_code}, Alarm:{alarm_1}, {alarm_2}, {alarm_3}", f"Hibakód:{fault_code}, Riasztás:{alarm_1}, {alarm_2}, {alarm_3}")
					)
				else:
					# Do not erroneously claim an alarm-free status when
					# the inverter refused some/all alarm registers.
					alert_svalue = (
						bilingual(f"Alarm status unavailable/incomplete; Fault code:{fault_code}", f"Riasztási állapot nem elérhető/hiányos; Hibakód:{fault_code}")
					)
				if not all(math.isfinite(float(value)) for value in (active_power, input_power)):
					raise ValueError("Invalid production data | Érvénytelen termelési adat")

				# --- ESZKÖZ FRISSÍTÉS ---
				self.UpdateDevice(15, 0, str(pv_01_voltage))
				self.UpdateDevice(16, 0, str(pv_02_voltage))
				self.UpdateDevice(17, 0, str(pv_01_current))
				self.UpdateDevice(18, 0, str(pv_02_current))
				self.UpdateDevice(5, 0, str(input_power))
				self.UpdateDevice(9, 0, str(phase_A_voltage))
				self.UpdateDevice(10, 0, str(phase_B_voltage))
				self.UpdateDevice(11, 0, str(phase_C_voltage))
				self.UpdateDevice(12, 0, str(phase_A_current))
				self.UpdateDevice(13, 0, str(phase_B_current))
				self.UpdateDevice(14, 0, str(phase_C_current))
				self.UpdateDevice(7, 0, str(reactive_power))
				self.UpdateDevice(1, 0, "{};0".format(max(0, float(active_power))))
				self.UpdateDevice(8, 0, str(efficiency))
				self.UpdateDevice(4, 0, str(internal_temperature))
				self.UpdateDevice(19, 0, str(anti_reverse_module_1_temp))
				self.UpdateDevice(20, 0, str(inv_module_a_temp))
				self.UpdateDevice(21, 0, str(inv_module_b_temp))
				self.UpdateDevice(22, 0, str(inv_module_c_temp))

				if alarms_complete and fault_code == 0 and not any((alarm_1, alarm_2, alarm_3)):
					alert_svalue = bilingual('Error code and alarm free status', 'Hibakód- és riasztásmentes állapot')
				self.UpdateDevice(27, 0, alert_svalue)
				self.inverter_data = {"power": float(active_power)}
				self.readBatteryPower()
				# Record a measured, battery-free standby. The timestamp is retained across restarts.
				# Mért, akkumulátor nélküli készenlét rögzítése; az időpont újraindításkor is megmarad.
				status = str(device_status)
				if status.lower() == "standby: no irradiation" and fault_code == 0 and abs(float(active_power)) <= 1 and abs(float(input_power)) <= 1 and getattr(getattr(self.bridge, "battery_type", None), "name", "") == "NONE" and (not self.battery_supported or (self.battery_power is not None and abs(self.battery_power) <= 1)):
					status = "Standby: no irradiation | Nincs besugárzás [" + datetime.now().isoformat(timespec="seconds") + "]"
				self.UpdateDevice(26, 0, status)
				self.standby_blocked = False
				self.findInverter()
				self.period_counter += 1
				if self.period_date != datetime.now().date() or self.period_counter % max(1, 600 // self.data_refresh_interval) == 0:
					self.updateProductionPeriods()
				if self.meter_data:
					self.calculateEnergy()


			except Exception as e:
				if polling and night is not None and isinstance(e, (OSError, asyncio.TimeoutError, ConnectionException, ConnectionInterruptedException)) and self.isNight() is not None:
					self._closeConnection()
					self.inverterUnavailable(night)
					return
				self.standby_blocked = True
				Domoticz.Error(bilingual(f'Data fetch failed: {type(e).__name__}: {e!r}', f"Adatlekérdezési hiba: {type(e).__name__}: {e!r}"))
				Domoticz.Log(bilingual('Closing connection and attempting to reconnect on next heartbeat...', "Kapcsolat lezárása; újracsatlakozás a következő időzített visszahíváskor..."))
				self._closeConnection()
				self.heartbeat_counter = 0
				return

	async def _create_bridge_safely(self):
		"""Connect using huawei-solar 2.4.0 or 2.5.0, clean up partial initialization.

		The upstream create_tcp_bridge() calls _create(await AsyncHuaweiSolar.create(...))
		without closing the low-level client when _create() raises (for example,
		a read of NB_PV_STRINGS/30071 fails). Using the same upstream _create()
		after creating the client ourselves lets us guarantee cleanup on failure.

		_create is a PRIVATE library helper, hence the narrow version guard.
		"""
		client = await AsyncHuaweiSolar.create(
			self.inverterserveraddress,
			int(self.inverterserverport),
			self.slave_id,
		)
		try:
			return await _create_bridge_from_client(client, self.slave_id)
		except BaseException:
			# Cancellation (wait_for timeout) also passes through this branch.
			try:
				await asyncio.wait_for(client.stop(), timeout=self.CLOSE_TIMEOUT)
				Domoticz.Log(bilingual('Partial Modbus connection closed after failed initialization', "A részlegesen létrejött Modbus kapcsolat lezárva a sikertelen inicializálás után"))
			except Exception as cleanup_exc:
				Domoticz.Error(bilingual(f'Partial Modbus cleanup failed: {type(cleanup_exc).__name__}: {cleanup_exc!r}', f"A részleges Modbus kapcsolat lezárása sikertelen: {type(cleanup_exc).__name__}: {cleanup_exc!r}"))
			raise

	def _connectInverter(self, night=None):
		self.standby_connection_failure = False
		Domoticz.Debug(bilingual('Connecting inverter (same loop, cleanup on init error)', "Kapcsolódás az inverterhez (azonos eseményhurok, takarítás inicializálási hiba esetén)"))
		try:
			bridge = self._run_async_task(
				self._create_bridge_safely(),
				"Inverter connection",
				timeout=self.CONNECT_TIMEOUT, log_errors=False,
			)
			Domoticz.Log(bilingual('Inverter connected successfully', "Sikeres inverterkapcsolat"))
			return bridge
		except Exception as e:
			if night is not None and isinstance(e, (OSError, asyncio.TimeoutError, ConnectionException, ConnectionInterruptedException)) and self.isNight() is not None:
				self.standby_connection_failure = True
				return None
			self.standby_blocked = True
			Domoticz.Error(bilingual(f'Inverter connection failed: {type(e).__name__}: {e!r}. Will retry on the next refresh interval.', f"Az inverterhez kapcsolódás sikertelen: {type(e).__name__}: {e!r}. Újrapróbálkozás a következő frissítéskor."))
			return None

	async def _async_stop_bridge(self, bridge):
		"""Huawei-solar 2.4.x and 2.5.x: close through bridge.stop().

		bridge.client is an AsyncHuaweiSolar wrapper and has no .close().
		bridge.stop() cancels its heartbeat and calls AsyncHuaweiSolar.stop(),
		which closes the underlying Modbus transport.
		"""
		await bridge.stop()
		await asyncio.sleep(0)

	def _closeConnection(self):
		bridge = self.bridge
		self.bridge = None
		if bridge is None:
			return
		Domoticz.Log(bilingual('Closing inverter bridge via await bridge.stop() (retaining loop)', "Az inverterkapcsolat lezárása await bridge.stop() hívással (eseményhurok megtartása)"))
		try:
			self._run_async_task(
				self._async_stop_bridge(bridge),
				"Connection close",
				timeout=self.CLOSE_TIMEOUT,
			)
		except Exception as e:
			Domoticz.Error(bilingual(f'Could not cleanly stop inverter bridge: {type(e).__name__}: {e!r}', f"Az inverterkapcsolat szabályos lezárása sikertelen: {type(e).__name__}: {e!r}"))
		# Never close/recreate event loop during reconnect. Only onStop closes it.


# --- DOMOTICZ ENTRY POINTS ---

global _plugin
_plugin = BasePlugin()

def onStart():
	global _plugin
	_plugin.onStart()

def onStop():
	global _plugin
	_plugin.onStop()

def onHeartbeat():
	global _plugin
	_plugin.onHeartbeat()

def onConnect(Connection, Status, Description):
	global _plugin
	_plugin.onConnect(Connection, Status, Description)


# Plugin utility functions | Plugin segédfüggvények

def DomoticzAPI(APICall):
	try:
		host = Parameters.get("Address", "127.0.0.1").strip()
		port = int(Parameters.get("Port", "8080"))
		if not host or any(c in host for c in "/?#@") or not 1 <= port <= 65535:
			raise ValueError(bilingual('Invalid Domoticz API address', 'Érvénytelen Domoticz API-cím'))
		url = "http://{}:{}/json.htm?{}".format(host, port, parse.urlencode(APICall) if isinstance(APICall, dict) else parse.quote(APICall, safe="&="))
		req = request.Request(url)
		username = Parameters.get("Username", "")
		if username:
			credentials = username + ":" + Parameters.get("Password", "")
			req.add_header("Authorization", "Basic " + base64.b64encode(credentials.encode()).decode())
		with request.urlopen(req, timeout=5) as response:
			payload = json.load(response)
		if payload.get("status") != "OK":
			raise ValueError(bilingual('Domoticz API did not return OK', 'A Domoticz API nem OK választ adott'))
		return payload
	except Exception as e:
		Domoticz.Error(f"Domoticz API error: {e} | Domoticz API hiba: {e}")
		return None
