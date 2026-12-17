"""
Huawei Inverter Extended python plugin for Domoticz
Original author: JWGracht
Upstream development: csutihu (V3.2)
Extended by: szelessav
Version: 1.1.1 (2026-12-16)
Sources: https://github.com/JWGracht/Domoticz-Huawei-Inverter
https://github.com/csutihu/Domoticz-plugin-for-Huawei-SUN2000-Inverter
"""
"""
<plugin key="Huawei_inverter_extended" name="Huawei Inverter Extended (modbus TCP/IP)" author="JWGracht, csutihu, Szelessav" version="1.1.1" wikilink="" externallink="https://github.com/szelessavalapitvany/Domoticz-Huawei-Inverter-Extended">
	<description>
		<h2>Huawei Inverter Extended</h2><br/>
		Monitoring Huawei SUN2000 inverters using local Modbus TCP without cloud services.<br/>
		Huawei SUN2000 inverterek monitorozása helyi Modbus TCP használatával, felhőszolgáltatás nélkül.
		<br/><br/>
		Huawei Smart Power Sensor, optional P1 smart meter and additional inverters for energy balance calculations.<br/>
		Huawei Smart Power Sensor, opcionális P1 okosmérő és további inverterek az energiaegyenleg számításához.
		<br/><br/>
		<h3>Setup and configuration / Beállítás és konfigurálás</h3>
		Enable Modbus TCP, enter the inverter IP address and configure optional P1 meter and additional inverter IDX values separated by commas.<br/>
		Engedélyezd a Modbus TCP kapcsolatot, add meg az inverter IP-címét és opcionálisan a P1 mérő és további inverterek vesszővel elválasztott IDX értékeit.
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
		<param field="Mode2" label="Modbus TCP Port" width="60px" required="true" default="502"/>
		<param field="Mode3" label="P1 or additional inverter IDX(s), comma-separated" width="300px" required="false"/>
		<param field="Mode4" label="Modbus Slave ID" width="60px" required="true" default="1"/>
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
# Original author: JWGracht; upstream modifications: csutihu (V3.2).
# Extended for local testing by Szelessav, version 1.0.0.
# Upstream license and attribution must be retained for redistribution.
import Domoticz
import asyncio
import traceback
import json
import math
import base64
import os
import re
from datetime import datetime, timedelta
from urllib import request, parse
from importlib.metadata import version, PackageNotFoundError
from huawei_solar import AsyncHuaweiSolar
from huawei_solar.bridge import _create as _create_bridge_from_client
from huawei_solar import register_names as rn, register_values as rv


class deviceparam:

	def __init__(self, unit, nvalue, svalue):
		self.unit = unit
		self.nvalue = nvalue
		self.svalue = svalue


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
	enabled = False
	inverterserveraddress = "127.0.0.1"
	inverterserverport = "502"
	bridge = None
	heartbeat_counter = 0
	data_refresh_interval = 60
	accumulated_yield_energy = 0

	async_loop = None
	ready = False
	CONNECT_TIMEOUT = 25  # seconds; worst-case cleanup adds up to 5s
	POLL_TIMEOUT = 40  # seconds; 26 register names can result in multiple Modbus requests
	CLOSE_TIMEOUT = 5  # seconds

	# Keep the previous 26 data items, but NEVER batch 32008..32010 alarms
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
		rn.ACCUMULATED_YIELD_ENERGY, rn.DAILY_YIELD_ENERGY,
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

		devicecreated = []

		# Solar production | Napelemes termelés
		if 1 not in Devices:
			Domoticz.Device(Name=self.tl.t('Energy Meter'), Unit=1, Type=243, Subtype=29, DeviceID="huawei_1", Switchtype=4, Used=1).Create()
			devicecreated.append(deviceparam(1, 0, '0;0'))
			self.addfavorite(Devices[1].ID)
		if 2 not in Devices:
			Domoticz.Device(Name=self.tl.t('Daily Energy Meter'), Unit=2, Type=243, Subtype=29, DeviceID="huawei_2", Switchtype=4, Used=1).Create()
			devicecreated.append(deviceparam(2, 0, '0;0'))
		if 3 not in Devices:
			Domoticz.Device(Name=self.tl.t('Total Energy'), Unit=3, Type=113, Subtype=0, DeviceID="huawei_3", Used=1).Create()
			devicecreated.append(deviceparam(3, 0, '0'))

		# Inverter measurements | Inverter mérési adatok
		if 4 not in Devices:
			Domoticz.Device(Name=self.tl.t('Internal Temp'), Unit=4, Type=80, Subtype=5, DeviceID="huawei_4", Used=1).Create()
			devicecreated.append(deviceparam(4, 0, '0'))
		if 5 not in Devices:
			Domoticz.Device(Name=self.tl.t('Input Power'), Unit=5, Type=248, Subtype=1, DeviceID="huawei_5", Used=1).Create()
			devicecreated.append(deviceparam(5, 0, '0'))
		if 6 not in Devices:
			Domoticz.Device(Name=self.tl.t('Active Power'), Unit=6, Type=248, Subtype=1, DeviceID="huawei_6", Used=1).Create()
			devicecreated.append(deviceparam(6, 0, '0'))
		if 7 not in Devices:
			Domoticz.Device(Name=self.tl.t('Reactive Power'), Unit=7, Type=248, Subtype=1, DeviceID="huawei_7", Used=1).Create()
			devicecreated.append(deviceparam(7, 0, '0'))
		if 8 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter Efficiency'), Unit=8, Type=243, Subtype=6, DeviceID="huawei_8", Used=1).Create()
			devicecreated.append(deviceparam(8, 0, '0'))

		# AC phase voltage | AC fázisfeszültség
		if 9 not in Devices:
			Domoticz.Device(Name=self.tl.t('L1 Voltage'), Unit=9, Type=243, Subtype=8, DeviceID="huawei_9", Used=1).Create()
			devicecreated.append(deviceparam(9, 0, '0'))
		if 10 not in Devices:
			Domoticz.Device(Name=self.tl.t('L2 Voltage'), Unit=10, Type=243, Subtype=8, DeviceID="huawei_10", Used=1).Create()
			devicecreated.append(deviceparam(10, 0, '0'))
		if 11 not in Devices:
			Domoticz.Device(Name=self.tl.t('L3 Voltage'), Unit=11, Type=243, Subtype=8, DeviceID="huawei_11", Used=1).Create()
			devicecreated.append(deviceparam(11, 0, '0'))

		# AC phase current | AC fázisáramerősség
		if 12 not in Devices:
			Domoticz.Device(Name=self.tl.t('L1 Current'), Unit=12, Type=243, Subtype=23, DeviceID="huawei_12", Used=1).Create()
			devicecreated.append(deviceparam(12, 0, '0'))
		if 13 not in Devices:
			Domoticz.Device(Name=self.tl.t('L2 Current'), Unit=13, Type=243, Subtype=23, DeviceID="huawei_13", Used=1).Create()
			devicecreated.append(deviceparam(13, 0, '0'))
		if 14 not in Devices:
			Domoticz.Device(Name=self.tl.t('L3 Current'), Unit=14, Type=243, Subtype=23, DeviceID="huawei_14", Used=1).Create()
			devicecreated.append(deviceparam(14, 0, '0'))

		# PV voltage and current | PV feszültség és áramerősség
		if 15 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV1 Voltage'), Unit=15, Type=243, Subtype=8, DeviceID="huawei_15", Used=1).Create()
			devicecreated.append(deviceparam(15, 0, '0'))
		if 16 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV2 Voltage'), Unit=16, Type=243, Subtype=8, DeviceID="huawei_16", Used=1).Create()
			devicecreated.append(deviceparam(16, 0, '0'))
		if 17 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV1 Current'), Unit=17, Type=243, Subtype=23, DeviceID="huawei_17", Used=1).Create()
			devicecreated.append(deviceparam(17, 0, '0'))
		if 18 not in Devices:
			Domoticz.Device(Name=self.tl.t('PV2 Current'), Unit=18, Type=243, Subtype=23, DeviceID="huawei_18", Used=1).Create()
			devicecreated.append(deviceparam(18, 0, '0'))

		# Additional temperatures | További hőmérsékletek
		if 19 not in Devices:
			Domoticz.Device(Name=self.tl.t('Anti Reverse Temp'), Unit=19, Type=80, Subtype=5, DeviceID="huawei_19", Used=1).Create()
			devicecreated.append(deviceparam(19, 0, '0'))
		if 20 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter L1 Modul Temp'), Unit=20, Type=80, Subtype=5, DeviceID="huawei_20", Used=1).Create()
			devicecreated.append(deviceparam(20, 0, '0'))
		if 21 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter L2 Modul Temp'), Unit=21, Type=80, Subtype=5, DeviceID="huawei_21", Used=1).Create()
			devicecreated.append(deviceparam(21, 0, '0'))
		if 22 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter L3 Modul Temp'), Unit=22, Type=80, Subtype=5, DeviceID="huawei_22", Used=1).Create()
			devicecreated.append(deviceparam(22, 0, '0'))

		# Inverter information and status | Inverter információk és állapot
		if 23 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter model'), Unit=23, Type=243, DeviceID="huawei_23", Subtype=19, Used=1).Create()
			devicecreated.append(deviceparam(23, 0, '-'))
		if 24 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter serial number'), Unit=24, Type=243, DeviceID="huawei_24", Subtype=19, Used=1).Create()
			devicecreated.append(deviceparam(24, 0, '-'))
		if 25 not in Devices:
			Domoticz.Device(Name=self.tl.t('Inverter rated power'), Unit=25, Type=243, DeviceID="huawei_25", Subtype=31, Options={"Custom": "1;W"}, Used=1).Create()
			devicecreated.append(deviceparam(25, 0, '0'))
		if 26 not in Devices:
			Domoticz.Device(Name=self.tl.t('Device Status'), Unit=26, Type=243, Subtype=19, DeviceID="huawei_26", Used=1).Create()
			devicecreated.append(deviceparam(26, 0, '-'))
			self.addfavorite(Devices[26].ID)
		if 27 not in Devices:
			Domoticz.Device(Name=self.tl.t('Alert'), Unit=27, Type=243, Subtype=19, DeviceID="huawei_27", Used=1).Create()
			devicecreated.append(deviceparam(27, 0, '-'))

		# External energy meter | Külső fogyasztásmérő
		if 28 not in Devices:
			Domoticz.Device(Name=self.tl.t('Grid import'), Unit=28, Type=243, DeviceID="huawei_28", Subtype=29, Switchtype=0, Used=1).Create()
			devicecreated.append(deviceparam(28, 0, '0;0'))
		if 29 not in Devices:
			Domoticz.Device(Name=self.tl.t('Grid export'), Unit=29, Type=243, DeviceID="huawei_29", Subtype=29, Switchtype=4, Used=1).Create()
			devicecreated.append(deviceparam(29, 0, '0;0'))
			self.addfavorite(Devices[29].ID)
		if 30 not in Devices:
			Domoticz.Device(Name=self.tl.t('Daily grid import'), Unit=30, Type=243, DeviceID="huawei_30", Subtype=31, Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(30, 0, '0'))
		if 31 not in Devices:
			Domoticz.Device(Name=self.tl.t('Daily grid export'), Unit=31, Type=243, DeviceID="huawei_31", Subtype=31, Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(31, 0, '0'))
		if 32 not in Devices:
			Domoticz.Device(Name=self.tl.t('Grid import power'), Unit=32, Type=243, DeviceID="huawei_32", Subtype=31, Options={"Custom": "1;kW"}, Used=1).Create()
			devicecreated.append(deviceparam(32, 0, '0'))
		if 33 not in Devices:
			Domoticz.Device(Name=self.tl.t('Grid export power'), Unit=33, Type=243, DeviceID="huawei_33", Subtype=31, Options={"Custom": "1;kW"}, Used=1).Create()
			devicecreated.append(deviceparam(33, 0, '0'))

		# Calculated energy measurements | Számított energetikai adatok
		if 34 not in Devices:
			Domoticz.Device(Name=self.tl.t('Instantaneous consumption'), Unit=34, Type=243, DeviceID="huawei_34", Subtype=31, Options={"Custom": "1;kW"}, Used=1).Create()
			devicecreated.append(deviceparam(34, 0, '0'))
		if 35 not in Devices:
			Domoticz.Device(Name=self.tl.t('Instantaneous self-consumption'), Unit=35, Type=243, DeviceID="huawei_35", Subtype=31, Options={"Custom": "1;kW"}, Used=1).Create()
			devicecreated.append(deviceparam(35, 0, '0'))
		if 36 not in Devices:
			Domoticz.Device(Name=self.tl.t('Self-consumption ratio'), Unit=36, Type=243, DeviceID="huawei_36", Subtype=31, Options={"Custom": "1;%"}, Used=1).Create()
			devicecreated.append(deviceparam(36, 0, '0'))
			self.addfavorite(Devices[36].ID)
		if 37 not in Devices:
			Domoticz.Device(Name=self.tl.t('Self-sufficiency ratio'), Unit=37, Type=243, DeviceID="huawei_37", Subtype=31, Options={"Custom": "1;%"}, Used=1).Create()
			devicecreated.append(deviceparam(37, 0, '0'))
			self.addfavorite(Devices[37].ID)
		if 38 not in Devices:
			Domoticz.Device(Name=self.tl.t('Daily household consumption'), Unit=38, Type=243, DeviceID="huawei_38", Subtype=31, Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(38, 0, '0'))
		if 39 not in Devices:
			Domoticz.Device(Name=self.tl.t('Daily solar self-consumption'), Unit=39, Type=243, DeviceID="huawei_39", Subtype=31, Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(39, 0, '0'))
		if 40 not in Devices:
			Domoticz.Device(Name=self.tl.t('Daily grid energy balance'), Unit=40, Type=243, DeviceID="huawei_40", Subtype=31, Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(40, 0, '0'))
		if 41 not in Devices:
			Domoticz.Device(Name=self.tl.t('Energy meter status'), Unit=41, Type=243, DeviceID="huawei_41", Subtype=19, Used=1).Create()
			devicecreated.append(deviceparam(41, 0, '-'))

		# Periodic production from actual Domoticz history | Időszakos termelés a rendelkezésre álló Domoticz előzményekből
		if 42 not in Devices:
			Domoticz.Device(Name=self.tl.t('Monthly Energy'), Unit=42, Type=243, Subtype=31, DeviceID="huawei_42", Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(42, 0, '0'))
		if 43 not in Devices:
			Domoticz.Device(Name=self.tl.t('Yearly Energy'), Unit=43, Type=243, Subtype=31, DeviceID="huawei_43", Options={"Custom": "1;kWh"}, Used=1).Create()
			devicecreated.append(deviceparam(43, 0, '0'))

		# Initialize newly created devices | Új eszközök inicializálása
		for device in devicecreated:
			self.UpdateDevice(device.unit, device.nvalue, device.svalue)



	def _run_async_task(self, coro, description="async operation", timeout=40, log_errors=True):
		description_hu = {"async operation": "Aszinkron művelet", "Data polling": "Adatlekérdezés", "Inverter identification": "Inverter azonosítása", "Inverter connection": "Inverterkapcsolat", "Connection close": "Kapcsolat lezárása", "Huawei meter polling": "Huawei mérő lekérdezése"}.get(description, description)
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
		Domoticz.Log(bilingual("Huawei Inverter Extended 1.1.1 started", "Huawei Inverter Extended 1.1.1 elindult"))
		# Parse unique external devices regardless of their order | Külső eszközök egyedi IDX-listája, sorrendtől függetlenül
		self.external_idxs = []
		for entry in Parameters.get("Mode3", "").split(","):
			entry = entry.strip()
			if not entry:
				continue
			if not entry.isdecimal() or int(entry) < 1:
				Domoticz.Error(bilingual("Invalid external IDX ignored: " + entry, "Érvénytelen külső IDX kihagyva: " + entry))
				continue
			if int(entry) not in self.external_idxs:
				self.external_idxs.append(int(entry))
		self.p1_idx = ""
		self.extra_inverters = {}
		self.external_meter_error = False
		self.battery_power = None
		self.battery_supported = False
		self.battery_checked = False
		self.period_counter = 0
		self.inverter_info_ready = False
		self.native_meter_available = None
		self.native_meter_seen = False
		self.native_meter_last = None
		self.native_meter_base = None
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
		self.inverterserverport = Parameters["Mode2"].strip()
		if not self.inverterserveraddress:
			Domoticz.Error(bilingual('Inverter address is empty; disabling callbacks', "Az inverter címe üres; a visszahívások letiltva"))
			return
		try:
			port = int(self.inverterserverport)
			self.slave_id = int(Parameters.get("Mode4", "1") or "1")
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
		Domoticz.Heartbeat(30)
		self.ready = True
		self.bridge = self._connectInverter()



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

	def _mark_timeout(self, units, state):
		for unit in units:
			if unit in Devices:
				try:
					Devices[unit].Update(nValue=Devices[unit].nValue,
											sValue=Devices[unit].sValue, TimedOut=int(state))
				except Exception as exc:
					Domoticz.Debug(bilingual('Timeout flag update failed: ' + str(exc), "Az időtúllépési jelző frissítése sikertelen: " + str(exc)))

	@staticmethod
	def _number(value):
		# Domoticz P1 JSON: power in W, counters in kWh.
		number = float(str(value).strip().split()[0])
		if not math.isfinite(number) or number < 0:
			raise ValueError(bilingual('Invalid meter measurement', 'Érvénytelen fogyasztásmérő adat'))
		return number

	@staticmethod
	def _power_watts(value):
		# Convert declared W/kW units without guessing | W/kW mértékegységek kezelése találgatás nélkül
		match = re.fullmatch(r"\s*([+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+))\s*([a-zA-Z]*)\s*", str(value))
		if not match:
			raise ValueError(bilingual("Invalid power value: " + str(value), "Érvénytelen teljesítmény: " + str(value)))
		num = float(match.group(1).replace(",", "."))
		unit = match.group(2).lower()
		if unit in ("", "w", "watt", "watts"):
			return num
		if unit in ("kw", "kilowatt", "kilowatts"):
			return num * 1000
		raise ValueError(bilingual("Unsupported power unit: " + unit, "Nem támogatott teljesítményegység: " + unit))

	def readP1Meter(self):
		# Detect by available fields, not by device type or vendor | Mezőalapú felismerés, nem típus vagy gyártó alapján
		self.extra_inverters = {}
		self.p1_idx = ""
		self.external_meter_error = False
		own_idx = Devices[1].ID if 1 in Devices else None
		for idx in self.external_idxs:
			if str(idx) == str(own_idx):
				Domoticz.Debug(bilingual("Own inverter IDX skipped: " + str(idx), "Saját inverter IDX kihagyva: " + str(idx)))
				continue
			try:
				payload = DomoticzAPI("type=command&param=getdevices&rid=" + str(idx))
				if payload is None or not payload.get("result"):
					raise ValueError("Missing Domoticz response | Hiányzó Domoticz válasz")
				device = payload["result"][0]
				if str(device.get("idx")) != str(idx):
					raise ValueError("IDX mismatch | IDX eltérés")
				if str(device.get("DeviceID", "")).lower() == "huawei_1" and str(device.get("HardwareID", "")) == str(Parameters.get("HardwareID", "")):
					continue
				if any(str(device.get(k, False)).lower() in ("true", "1") for k in ("HaveTimeout", "HardwareDisabled")):
					raise ValueError("Timed out or disabled | Időtúllépés vagy letiltott eszköz")
				keys = device.keys()
				if all(k in keys for k in ("Usage", "UsageDeliv", "Counter", "CounterDeliv")):
					if self.p1_idx:
						Domoticz.Log(bilingual("Additional bidirectional meter ignored: " + str(idx), "További kétirányú mérő kihagyva: " + str(idx)))
						continue
					ip, ep = self._power_watts(device["Usage"]), self._power_watts(device["UsageDeliv"])
					ti, te = self._number(device["Counter"]), self._number(device["CounterDeliv"])
					di = self._number(device["CounterToday"]) if "CounterToday" in keys else None
					de = self._number(device["CounterDelivToday"]) if "CounterDelivToday" in keys else None
					self.updateMeter(ip, ep, ti, te, di, de)
					self.p1_idx = str(idx)
					self.UpdateDevice(41, 0, bilingual("P1 meter: OK", "P1 mérő: rendben"))
				elif "Usage" in keys and ("CounterToday" in keys or "Counter" in keys) and "UsageDeliv" not in keys and "CounterDeliv" not in keys:
					self.extra_inverters[idx] = max(0.0, self._power_watts(device["Usage"]))
				else:
					Domoticz.Debug(bilingual("Unsupported external device skipped: " + str(idx), "Nem támogatott külső eszköz kihagyva: " + str(idx)))
			except Exception as exc:
				self.external_meter_error = True
				Domoticz.Error(bilingual("External IDX read failed: ", "Külső IDX lekérdezési hiba: ") + str(idx) + ": " + str(exc))
		if self.external_idxs and not self.p1_idx and self.external_meter_error:
			self.UpdateDevice(41, 0, bilingual("External meter/inverter unavailable", "Külső mérő/inverter nem elérhető"))
		if self.loglevel == "Verbose":
			self.WriteLog(bilingual("Additional inverter power (W): ", "További inverterek teljesítménye (W): ") + str(self.extra_inverters), "Verbose")

	def updateMeter(self, ip, ep, ti, te, di=None, de=None):
		# Power in W, cumulative and daily energy in kWh | Teljesítmény W-ban, energia kWh-ban
		self.UpdateDevice(28, 0, f"{ip};{ti * 1000:.3f}")
		self.UpdateDevice(29, 0, f"{ep};{te * 1000:.3f}")
		self.UpdateDevice(32, 0, round(ip / 1000, 3))
		self.UpdateDevice(33, 0, round(ep / 1000, 3))
		self.meter_data = dict(ip=ip, ep=ep, di=di, de=de)
		if di is None or de is None:
			self._mark_timeout((30, 31, 38, 39, 40), False)
		else:
			self.UpdateDevice(30, 0, round(di, 3))
			self.UpdateDevice(31, 0, round(de, 3))
			self.UpdateDevice(40, 0, round(de - di, 3))

	def nativeDailyEnergy(self, ti, te):
		# Do not invent midnight counters | Ne becsüljünk éjféli mérőállást előzmény nélkül
		now = datetime.now()
		previous = self.native_meter_last
		base = self.native_meter_base
		if previous:
			stamp, old_i, old_e = previous
			if now < stamp or ti < old_i or te < old_e:
				base = None
			elif now.date() != stamp.date():
				# First reading after midnight is an approximate baseline only if polling was continuous.
				# Az éjfél utáni első minta csak folyamatos mérés esetén közelítő referencia.
				midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
				limit = timedelta(seconds=self.data_refresh_interval + 90)
				base = (now.date(), ti, te) if stamp <= midnight <= now and now - stamp <= limit else None
		self.native_meter_last = (now, ti, te)
		self.native_meter_base = base
		if base and base[0] == now.date():
			return ti - base[1], te - base[2]
		return None, None

	async def _poll_huawei_meter(self):
		# Read separately from inverter measurements | Az inverter méréseitől külön olvassuk
		client = self.bridge.client
		status = await client.get(rn.METER_STATUS, self.slave_id)
		if status.value != rv.MeterStatus.NORMAL:
			return None
		power = await client.get(rn.POWER_METER_ACTIVE_POWER, self.slave_id)
		imported = await client.get(rn.GRID_ACCUMULATED_ENERGY, self.slave_id)
		exported = await client.get(rn.GRID_EXPORTED_ENERGY, self.slave_id)
		return power.value, imported.value, exported.value

	def readHuaweiMeter(self):
		try:
			data = self._run_async_task(self._poll_huawei_meter(), "Huawei meter polling", timeout=12, log_errors=False)
			if data is None:
				self.huaweiMeterUnavailable()
				return
			power, ti, te = data
			power = float(power)
			if not math.isfinite(power):
				raise ValueError(bilingual("Invalid meter power", "Érvénytelen mérőteljesítmény"))
			ti, te = self._number(ti), self._number(te)
			# Huawei: positive export, negative import | Huawei: pozitív visszatáplálás, negatív vételezés
			di, de = self.nativeDailyEnergy(ti, te)
			self.updateMeter(max(0, -power), max(0, power), ti, te, di, de)
			if self.native_meter_available is not True:
				Domoticz.Log(bilingual("Huawei energy meter available", "A Huawei fogyasztásmérő elérhető"))
			self.native_meter_available = True
			self.native_meter_seen = True
			if di is None:
				self.UpdateDevice(41, 0, bilingual("Huawei meter: waiting for midnight baseline", "Huawei mérő: várakozás az éjféli referenciaértékre"))
			else:
				self.UpdateDevice(41, 0, bilingual("Huawei meter: OK (daily values approximate)", "Huawei mérő: rendben (közelítő napi értékek)"))
		except Exception as exc:
			self.huaweiMeterUnavailable(communication_error=getattr(self, "native_meter_seen", False))
			self.WriteLog(bilingual("Huawei meter read failed", "Huawei mérő lekérdezése sikertelen") + ": " + repr(exc), "Verbose")

	def huaweiMeterUnavailable(self, communication_error=False):
		# Optional meter: report state transitions only | Opcionális mérő: csak állapotváltozás naplózása
		self.meter_data = {}
		# Keep last values and counters if optional data is missing | Opcionális adathiány esetén az utolsó értékek és számlálók megőrzése
		self._mark_timeout(range(28, 41), communication_error)
		message = bilingual("Huawei energy meter unavailable", "A Huawei fogyasztásmérő nem elérhető")
		self.UpdateDevice(41, 0, message)
		if self.native_meter_available is not False:
			Domoticz.Log(message)
		self.native_meter_available = False


	def calculateEnergy(self):
		try:
			m = self.meter_data
			# Own production device is never changed | A saját termelési eszköz értéke változatlan
			production = max(0.0, self.inverter_data["power"]) + sum(self.extra_inverters.values())
			daily = self.inverter_data["daily"]
			if (self.battery_supported and self.battery_power is None) or (self.battery_power is not None and abs(self.battery_power) > 1):
				self._mark_timeout(range(34, 40), False)
				self.UpdateDevice(41, 0, bilingual("Battery active: battery-free balance disabled", "Aktív akkumulátor: az akkumulátor nélküli energiamérleg letiltva"))
				return
			# Net site exchange, matching Solplanet's instantaneous convention.
			net = m["ip"] - m["ep"]
			consumption = production + net
			own = production - m["ep"]
			if not all(math.isfinite(x) for x in (production, daily, consumption, own)):
				raise ValueError(bilingual('Non-finite energy data', 'Nem véges energiaadat'))
			if consumption < 0 or own < 0:
				self._mark_timeout(range(34, 38), True)
				self.UpdateDevice(41, 0, bilingual('Instantaneous balance inconsistent', 'A pillanatnyi energiaegyenleg ellentmondásos'))
			else:
				for unit, value in ((34, consumption / 1000), (35, own / 1000),
									(36, 100 * own / production if production else 0),
									(37, 100 * own / consumption if consumption else 0)):
					self.UpdateDevice(unit, 0, round(value, 3))
			# Do not invent daily energy for additional inverters | Más inverterek napi energiáját nem becsüljük
			if self.extra_inverters or m["di"] is None or m["de"] is None:
				self._mark_timeout((38, 39), False)
				return
			daily_own = daily - m["de"]
			if daily_own < 0 or daily < 0:
				self._mark_timeout((38, 39), True)
				self.UpdateDevice(41, 0, bilingual('Daily balance inconsistent', 'A napi energiaegyenleg ellentmondásos'))
			else:
				self.UpdateDevice(38, 0, round(daily_own + m["di"], 3))
				self.UpdateDevice(39, 0, round(daily_own, 3))
		except Exception as exc:
			self._mark_timeout(range(34, 40), True)
			Domoticz.Error(bilingual('Energy balance failed: ' + str(exc), "Az energiaegyenleg számítása sikertelen: " + str(exc)))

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
			payload = DomoticzAPI("type=command&param=graph&sensor=counter&range=year&idx=" + str(idx))
			if payload is None:
				return
			now = datetime.now().date()
			totals = {"month": 0.0, "year": 0.0}
			today_seen = False
			for entry in payload.get("result", []):
				try:
					day = datetime.strptime(str(entry["d"])[:10], "%Y-%m-%d").date()
					if day.year != now.year or day > now:
						continue
					# The counter graph's daily v is already in kWh.
					value = float(str(entry["v"]).replace(",", "."))
					if not math.isfinite(value) or value < 0:
						continue
					totals["year"] += value
					if day.month == now.month:
						totals["month"] += value
					if day == now:
						today_seen = True
				except (KeyError, ValueError, TypeError):
					continue
			if not today_seen:
				today = max(0.0, self.inverter_data["daily"])
				totals["month"] += today
				totals["year"] += today
			self.UpdateDevice(42, 0, round(totals["month"], 3))
			self.UpdateDevice(43, 0, round(totals["year"], 3))
		except Exception as exc:
			Domoticz.Debug(bilingual("Production history unavailable: ", "Termelési előzmények nem elérhetők: ") + str(exc))

	def findInverter(self):
		if self.inverter_info_ready:
			return
		try:
			async def read_info():
				return await self.bridge.batch_update([rn.MODEL_NAME, rn.SERIAL_NUMBER, rn.RATED_POWER])
			info = self._run_async_task(read_info(), "Inverter identification", timeout=10)
			for unit, register in ((23, rn.MODEL_NAME), (24, rn.SERIAL_NUMBER), (25, rn.RATED_POWER)):
				self.UpdateDevice(unit, 0, info[register].value)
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
		including gaps. Asking for all 26 values in one batch can create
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

	def onHeartbeat(self):
		if not self.ready:
			return
		Domoticz.Debug(bilingual('onHeartbeat called', "Időzített visszahívás elindult"))

		self.heartbeat_counter += 1
		if self.heartbeat_counter * 30 >= self.data_refresh_interval:
			self.heartbeat_counter = 0

			self.inverter_data = {}
			self.meter_data = {}
			if self.external_idxs:
				self.readP1Meter()
			if self.bridge is None:
				Domoticz.Error(bilingual('Inverter connection is not established. Trying to reconnect...', "Nincs kapcsolat az inverterrel. Újracsatlakozási kísérlet..."))
				self.bridge = self._connectInverter()
				if self.bridge:
					Domoticz.Log(bilingual('Reconnected successfully.', "Sikeres újracsatlakozás."))
					# NEM TÉRHETÜNK VISSZA, HA SIKERES A RECONNECT, AZONNAL LE KELL KÉRDEZNI!
				else:
					self._mark_timeout(range(34, 40), True)
					if not self.p1_idx:
						self.huaweiMeterUnavailable(communication_error=True)
					return # Visszatér, ha a reconnect sem sikerült

			# The alarm block 32008..32010 is physically separate from PV
			# 32016..32019; never allow batch_update to merge over the gap.
			try:
				Domoticz.Debug(bilingual('Data fetch started (measurement and alarm groups)...', "Adatlekérdezés elindult (mérési és riasztási csoportok)..."))
				result, alarms_complete = self._run_async_task(
					self._poll_measurements_and_alarms(),
					"Data polling",
					timeout=self.POLL_TIMEOUT,
				)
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
				accumulated_yield_energy = (result['accumulated_yield_energy'].value*1000)
				daily_yield_energy = (result['daily_yield_energy'].value*1000)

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
				self.UpdateDevice(6, 0, str(active_power))
				self.UpdateDevice(7, 0, str(reactive_power))
				self.UpdateDevice(1, 0, str(active_power)+";"+str(accumulated_yield_energy))
				self.UpdateDevice(2, 0, f"0;{str(daily_yield_energy)}")
				self.UpdateDevice(3, 0, str(accumulated_yield_energy))
				self.UpdateDevice(8, 0, str(efficiency))
				self.UpdateDevice(4, 0, str(internal_temperature))
				self.UpdateDevice(19, 0, str(anti_reverse_module_1_temp))
				self.UpdateDevice(20, 0, str(inv_module_a_temp))
				self.UpdateDevice(21, 0, str(inv_module_b_temp))
				self.UpdateDevice(22, 0, str(inv_module_c_temp))
				self.UpdateDevice(26, 0, str(device_status))

				if alarms_complete and fault_code == 0 and not any((alarm_1, alarm_2, alarm_3)):
					alert_svalue = bilingual('Error code and alarm free status', 'Hibakód- és riasztásmentes állapot')
				self.UpdateDevice(27, 0, alert_svalue)
				self.inverter_data = {"power": float(active_power), "daily": float(daily_yield_energy) / 1000}
				self.findInverter()
				self.period_counter += 1
				if self.period_counter == 1 or self.period_counter % max(1, 600 // self.data_refresh_interval) == 0:
					self.updateProductionPeriods()
				self.readBatteryPower()
				if not self.p1_idx:
					self.readHuaweiMeter()
				if self.meter_data:
					self.calculateEnergy()


			except Exception as e:
				self._mark_timeout(range(34, 40), True)
				if not self.p1_idx:
					self.huaweiMeterUnavailable(communication_error=True)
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

	def _connectInverter(self):
		Domoticz.Log(bilingual('Connecting inverter (same loop, cleanup on init error)', "Kapcsolódás az inverterhez (azonos eseményhurok, takarítás inicializálási hiba esetén)"))
		try:
			bridge = self._run_async_task(
				self._create_bridge_safely(),
				"Inverter connection",
				timeout=self.CONNECT_TIMEOUT,
			)
			Domoticz.Log(bilingual('Inverter connected successfully', "Sikeres inverterkapcsolat"))
			return bridge
		except Exception as e:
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


# Plugin utility functions | Plugin segédfüggvények

def DomoticzAPI(APICall):
	try:
		host = Parameters.get("Address", "127.0.0.1").strip()
		port = int(Parameters.get("Port", "8080"))
		if not host or any(c in host for c in "/?#@") or not 1 <= port <= 65535:
			raise ValueError(bilingual('Invalid Domoticz API address', 'Érvénytelen Domoticz API-cím'))
		url = "http://{}:{}/json.htm?{}".format(host, port, parse.quote(APICall, safe="&="))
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