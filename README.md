# Huawei Inverter Extended for Domoticz

[English](#english) | [Magyar](#magyar)

![Version](https://img.shields.io/badge/Version-1.3.0-blue)
![Platform](https://img.shields.io/badge/Platform-Domoticz-blue)
![OpenWrt](https://img.shields.io/badge/OpenWrt-supported-blue)
![Python](https://img.shields.io/badge/Python-3-green)
![Communication](https://img.shields.io/badge/Communication-Modbus_TCP-orange)
![Languages](https://img.shields.io/badge/Languages-17-green)
![Cloud](https://img.shields.io/badge/Cloud-not_required-brightgreen)

<a id="english"></a>

## English

**Version 1.3.0 – 2026-12-28**

Huawei Inverter Extended is a Python plugin for Domoticz that provides local monitoring of Huawei SUN2000 solar inverters using Modbus TCP communication.

The plugin is part of the Szélessáv Smart Home project developed by the Szélessáv Public Benefit Foundation.

It operates locally without requiring Huawei FusionSolar cloud services, an internet connection during normal operation or a manufacturer-specific user account.

In addition to inverter monitoring, the plugin supports external P1 smart meters, multiple solar inverters from different manufacturers and extended energy balance calculations.

### Website and detailed documentation

**[Huawei Inverter Extended – Szélessáv Smart Home](https://www.szelessavmuhely.hu/en/huawei_inverter)**

### Dashboard

![Huawei Inverter Extended Domoticz Dashboard](docs/dashboard.png)

### Features

- Local, cloud-independent Modbus TCP communication
- Automatic inverter identification
- Instantaneous solar production
- Daily, monthly and annual energy production
- Automatic cumulative energy counting by Domoticz
- Optional historical daily production import from FusionSolar ZIP/XLSX reports
- Single-phase and three-phase inverter monitoring
- Individual phase voltage and current measurements
- PV1 and PV2 voltage and current monitoring
- DC input power
- Active and reactive power
- Inverter efficiency
- Internal temperature monitoring
- Inverter operating status and alarms
- Optional external Domoticz P1 smart meter integration
- HomeWizard P1 and ADA P1 compatibility
- Multiple inverter support
- Manufacturer-independent energy monitoring
- P1-based grid import and export readings for energy balance calculations
- Self-consumption ratio
- Self-sufficiency ratio
- Automatic creation of 28 Domoticz devices
- Improved handling of unsupported measurement points and confirmed nighttime standby
- Multilingual support with 17 languages
- Configurable data refresh interval

### Optional external P1 meter – no manufacturer-specific meter integration

Version 1.3.0 uses the same manufacturer-independent approach as the other Szélessáv inverter plugins. The Huawei inverter supplies its own production and diagnostic measurements; an existing Domoticz P1 meter supplies grid import and export power.

Direct Huawei Smart Power Sensor polling and fallback to a manufacturer-specific meter have been removed. The inverter can be monitored without any P1 meter.

| Feature | Inverter only | Inverter + external P1 |
|---|---|---|
| Solar production and cumulative energy | Yes | Yes |
| Electrical measurements and diagnostics | Yes | Yes |
| Daily, monthly and yearly production | Yes | Yes |
| Historical production import | Yes | Yes |
| Self-consumption ratio | 0% placeholder | Calculated |
| Self-sufficiency ratio | 0% placeholder | Calculated |

Grid import, grid export, household consumption and locally used solar power are inputs or intermediate values for the percentage calculations, not additional devices created by this plugin. The external meter retains its own grid measurement devices.

If no P1 meter is configured, including when only additional inverters are listed, the two ratios are updated to 0%. This is a placeholder for an unused function, not a measured energy balance. Invalid configured external data is logged and the previous ratio values are retained; independent inverter polling continues.

### Multiple inverter support

The plugin can include production from additional solar inverters already integrated into Domoticz.

Additional inverters may be manufactured by Huawei, Solplanet, Fronius, SMA or any other manufacturer, provided that compatible production data is available through the Domoticz JSON API.

External devices are identified by their available measurement fields rather than their manufacturer, hardware type or device subtype.

The plugin automatically:

- Recognizes bidirectional P1 smart meters.
- Recognizes unidirectional inverter production devices.
- Combines instantaneous AC production from multiple inverters.
- Filters duplicate IDX identifiers.
- Prevents double counting of its own inverter production.

Combined production is used for system-wide energy calculations.

The Huawei inverter's own production devices and historical records remain independent of additional inverter production.

### External P1 smart meter compatibility

Compatible integrations include:

- HomeWizard Wi-Fi P1 Meter
- HomeWizard Wi-Fi P1 Meter Extended
- ADA P1 Meter
- Other compatible Domoticz bidirectional electricity meters

The plugin retrieves measurement data through the Domoticz JSON API (`getdevices&rid=IDX`). A P1 device must expose `Usage`, `UsageDeliv`, `Counter` and `CounterDeliv`. An additional inverter must expose `Usage` and `CounterToday` or `Counter`, without either delivery field. Only one bidirectional P1 meter may be configured. Power is normalized to watts.

No modifications to the existing P1 integration are required.

### Energy balance calculations

The plugin calculates instantaneous energy performance indicators using inverter production and grid measurements.

```text
Total solar production =
    Huawei production + additional inverter production

Household consumption =
    Total solar production + grid import - grid export

Solar self-consumption =
    Total solar production - grid export

Self-consumption ratio (%) =
    Solar self-consumption / total solar production × 100

Self-sufficiency ratio (%) =
    Solar self-consumption / household consumption × 100
```

Division by zero is handled automatically, resulting in a displayed value of 0%.

#### Example

| Measurement | Value |
|---|---:|
| Huawei inverter production | 3,000 W |
| Additional inverter production | 2,000 W |
| Total solar production | 5,000 W |
| Household consumption | 2,000 W |
| Grid import | 0 W |
| Grid export | 3,000 W |
| Solar self-consumption | 2,000 W |
| Self-consumption ratio | 40% |
| Self-sufficiency ratio | 100% |

These calculations represent instantaneous operating conditions in systems without active battery charging or discharging. If active battery power is detected or a supported battery reading is unavailable, the ratios are not recalculated. The ratios are limited to 0–100%.

### Daily, monthly and annual production

The main production device (Unit 1, Energy Meter) uses the Domoticz automatic energy counting mode (`EnergyMeterMode=1`). The plugin sends the inverter's own instantaneous AC power; Domoticz calculates its cumulative energy and daily production. Additional inverter production is never added to this device.

Monthly Energy (Unit 42) and Yearly Energy (Unit 43) sum the available daily production history of Unit 1. Complete history for every day is not required. Missing historical days can be filled from FusionSolar reports. Existing counters are not reset by ordinary plugin restarts.

### FusionSolar historical production import

> [!IMPORTANT]
> **Domoticz 2025.2 or newer is recommended as the minimum version for historical data import.** Domoticz 2023.2 has a historical API bug that can overwrite the live value of an automatic kWh counter. The corresponding historical write path is corrected in the 2025.2 and 2026.4 source code. End-to-end import validation on these newer versions is still pending. Do not enable import on 2023.2; normal monitoring does not require the import function.

The optional import fills missing, completed daily production records of the Huawei inverter via the Domoticz JSON API, without direct SQLite access or extra Python packages.

#### Preparing and importing reports

1. Export daily inverter production reports from Huawei FusionSolar in XLSX format, or download a ZIP containing XLSX reports. Use reports for **this inverter only**, not the combined production of multiple inverters.
2. Start the plugin once to create the `import` directory, or create it inside the plugin directory yourself.
3. Copy the XLSX or ZIP files into that directory. Files inside ZIP archives are read directly, without manual extraction.
4. In **Setup → Hardware**, select the Huawei plugin and set **Data import / Adatimport** to **Yes / Igen**. Save the settings to restart the plugin.
5. The plugin reads the files before normal polling, checks the existing daily history in Domoticz, skips dates that already have a record (including zero values), and inserts only missing completed days. The current day and future dates are skipped.
6. On success, the plugin attempts to reset the import setting to **No / Nem** automatically. Check the Domoticz log and the Unit 1 historical graph. If the setting remains enabled, turn it off manually.

The supported daily report headers are:

| English | Hungarian |
|---|---|
| Statistical time | Statisztikai idő |
| Inverter yield (kWh) | Inverter hozama (kWh) |
| Total yield (kWh) | Teljes hozam (kWh) |

Dates must be in YYYY-MM-DD format. English and Hungarian report headers are recognized. Identical duplicate records are consolidated; conflicting source records are rejected. Only the first XLSX worksheet is processed. Re-running the import skips existing history; source files are not deleted.

Example plugin folder:

```text
Domoticz-Huawei-Inverter-Extended/
├── plugin.py
├── requirements.txt
├── huawei_translate_en.json
├── huawei_translate_hu.json
└── import/
    ├── production-2024.zip
    └── production-2025.xlsx
```

Import affects Unit 1 production history only. It does not reconstruct historical P1 data, instantaneous measurements, or historical self-consumption and self-sufficiency percentages. Monthly and yearly totals use available daily records on subsequent normal refresh cycles. Back up the Domoticz database before the first import and verify both the daily records and the live automatic counter after importing; importing daily records is not a guarantee of matching the inverter's lifetime counter.

### Automatic device management

All 28 devices are created at startup if missing. New numeric devices start at zero and text devices at "-". Existing devices are not reinitialized on normal restarts.

![Huawei Inverter Extended Domoticz Devices](docs/devices.png)

| Unit | Device |
|---|---|
| 1 | Energy Meter – AC power and automatically counted energy |
| 4 | Internal temperature |
| 5 | DC input power |
| 7 | Reactive power |
| 8 | Inverter efficiency |
| 9–11 | L1–L3 voltage |
| 12–14 | L1–L3 current |
| 15–16 | PV1–PV2 voltage |
| 17–18 | PV1–PV2 current |
| 19 | Anti-reverse module temperature |
| 20–22 | Inverter L1–L3 module temperature |
| 23–25 | Inverter model, serial number, rated power |
| 26–27 | Device status, alert |
| 36–37 | Self-consumption ratio, self-sufficiency ratio |
| 42–43 | Monthly Energy, Yearly Energy |

The main energy meter and both percentage devices are marked as favorites when created. Unsupported numeric registers confirmed by the inverter and unused phases are handled with zero values. Successful device updates clear timeout status; actual communication errors do not generate artificial zero measurements. Disabled devices are not automatically reactivated.

### Nighttime standby

If the inverter has reported a confirmed battery-free standby state with no irradiation and is subsequently inaccessible during that same night, instantaneous solar production and relevant power/current values are set to zero, while other measurements and the cumulative counter are preserved. The external P1 meter continues to be queried independently, and additional inverter production is considered when a valid balance can be calculated. Daytime communication failures and unconfirmed nighttime failures are not treated as normal standby.

### Requirements

- Domoticz with Python plugin support; 2025.2 or newer recommended for historical import
- Compatible Huawei SUN2000 solar inverter
- Enabled local Modbus TCP communication
- Local network access to the inverter or communication module
- Python 3.11 or newer, compatible with the selected libraries
- Python pip
- Git
- Compatible huawei-solar and pymodbus Python libraries

#### Supported Python library versions

| huawei-solar | pymodbus |
|---|---|
| 2.4.0 | 3.8.x |
| 2.4.5 | 3.8.x |
| 2.5.0 | 3.11.x |

The plugin is designed for the listed huawei-solar 2.x versions.

The included `requirements.txt` file specifies the recommended dependency versions:

```text
huawei-solar==2.5.0
pymodbus==3.11.4
```

### Installation

> [!IMPORTANT]
> **Mandatory Python dependencies**
>
> Unlike the Solplanet and Fronius inverter plugins, Huawei Inverter Extended requires additional Python libraries.
>
> Simply cloning the GitHub repository is not sufficient.
>
> The required Python libraries must be installed before adding the plugin as hardware in Domoticz.
>
> Without these dependencies, Domoticz cannot load the plugin and may report:
>
> `ModuleNotFoundError: No module named 'huawei_solar'`

#### Step 1 – Download the plugin

Navigate to your Domoticz plugins directory:

```bash
cd /path/to/domoticz/plugins
git clone https://github.com/szelessavalapitvany/Domoticz-Huawei-Inverter-Extended.git
```

For the Szélessáv OpenWrt Smart Home system, the plugins directory is typically:

```bash
cd /lib/domoticz/plugins
git clone https://github.com/szelessavalapitvany/Domoticz-Huawei-Inverter-Extended.git
```

#### Step 2 – Install mandatory Python dependencies

Navigate to the newly created plugin directory:

```bash
cd Domoticz-Huawei-Inverter-Extended
```

Install the required Python libraries:

```bash
python3 -m pip install -r requirements.txt
```

> [!IMPORTANT]
> The Python libraries must be installed in the same Python environment that Domoticz uses to execute its Python plugins.
>
> If Domoticz uses a virtual Python environment, activate it before running the installation command.
>
> If Domoticz runs inside a Docker container, the dependencies must be available inside that container.
>
> The exact Python environment depends on your platform and Domoticz installation.

#### Step 3 – Verify the installation

```bash
python3 -c "from huawei_solar import AsyncHuaweiSolar; print('Import OK')"
```

Expected output:

```text
Import OK
```

The verification command must use the same Python environment as Domoticz.

#### Step 4 – Restart Domoticz

Restart the Domoticz service using the appropriate method for your operating system.

For the Szélessáv OpenWrt Smart Home system:

```bash
/etc/init.d/domoticz restart
```

#### Step 5 – Add the hardware

Navigate to:

**Setup → Hardware**

Select:

**Huawei Inverter Extended (modbus TCP/IP)**

Configure the inverter connection and optional energy meter settings.

### Huawei inverter configuration

Local Modbus TCP communication must be enabled on the Huawei inverter or its communication module.

The configuration procedure depends on the inverter model, firmware version and communication hardware.

The default Modbus TCP port is 502. Some installations may use a different port.

Available Modbus TCP services can be discovered on your local network using Nmap:

```bash
nmap -p 502,6607 --open 192.168.1.0/24
```

Replace the example network range with your own local network range.

A static DHCP lease or a permanent local IP address is recommended.

**Do not expose the Modbus TCP port directly to the internet.**

### Domoticz hardware configuration

![Huawei Inverter Extended Hardware Configuration](docs/hardware.png)

Screenshots may show an earlier plugin version; the current configuration is listed below.

| Parameter | Description | Default |
|---|---|---|
| Domoticz IP Address | Domoticz server IP address | 127.0.0.1 |
| Domoticz HTTP Port | Domoticz HTTP port | 8080 |
| Domoticz Username | Optional API username | Empty |
| Domoticz Password | Optional API password | Empty |
| Inverter IP Address | Huawei inverter or communication module IP address | Required |
| Modbus TCP Port, Slave ID | Modbus port and slave identifier, separated by a comma | 502,1 |
| P1 or additional inverter IDX(s), comma-separated | External P1 meter and additional inverter device identifiers | Empty |
| Data import / Adatimport | Import missing daily production records at startup | No / Nem |
| Update cycle minutes | Data refresh interval in minutes | 1 |
| Logging Level | Logging verbosity | Normal |

### P1 meter and additional inverter configuration

Enter the corresponding Domoticz device IDX identifiers separated by commas.

| Example | Description |
|---|---|
| Empty | Huawei inverter only, no P1 |
| 433 | Additional inverter only, no P1 |
| 376 | External P1 smart meter |
| 376,433 | P1 meter and one additional inverter |
| 376,433,520 | P1 meter and two additional inverters |
| 433,376 | Additional inverter and P1 meter in reverse order |

The order of IDX identifiers does not matter.

Duplicate identifiers and the plugin's own production device are excluded from additional production calculations.

The IDX identifiers above are examples only. Use the actual identifiers from your own Domoticz installation.

### Updating the plugin

Navigate to the existing plugin directory:

```bash
cd /path/to/domoticz/plugins/Domoticz-Huawei-Inverter-Extended
git pull
```

If the Python dependencies have changed, install the updated requirements:

```bash
python3 -m pip install -r requirements.txt
```

Remember to use the Python environment used by Domoticz.

For the Szélessáv OpenWrt Smart Home system, the plugin directory is typically:

```bash
cd /lib/domoticz/plugins/Domoticz-Huawei-Inverter-Extended
git pull
```

Restart Domoticz after updating.

On OpenWrt:

```bash
/etc/init.d/domoticz restart
```

Creating a backup of the Domoticz database before updating is recommended.

#### Upgrading from an earlier plugin version to 1.3.0

- Check the new combined Modbus TCP Port, Slave ID field (for example 502,1) and leave Data import set to No until needed.
- The separate daily/total production and redundant meter/consumption devices are no longer created. Old devices with Units 2, 3, 6, 28–35 and 38–41 may remain after upgrading; remove them manually only if no longer needed.
- Unit 1 now requires automatic energy counting mode (EnergyMeterMode=1). An existing manually counted device is not automatically converted; check its calculation mode before starting the new version. If you choose to recreate the device, deleting the old device also deletes its associated history. Back it up first.
- Historical import is optional. Do not use it to bypass the migration of an existing production device.

### Supported languages

The supplied translation package contains 17 languages. Language selection follows the Domoticz language code; English is the fallback. Actual availability also depends on the language settings exposed by Domoticz.

| Language | Code |
|---|---|
| English | en |
| Hungarian | hu |
| German | de |
| French | fr |
| Dutch | nl |
| Italian | it |
| Spanish | es |
| Portuguese | pt |
| Polish | pl |
| Czech | cs |
| Danish | da |
| Finnish | fi |
| Japanese | ja |
| Norwegian | no |
| Russian | ru |
| Swedish | sv |
| Chinese | zh |

Translation files are stored in the plugin directory as `huawei_translate_<code>.json`. If the Czech translation from the older ZIP is named `huawei_translate_cz.json`, rename it to `huawei_translate_cs.json` to match the Domoticz language code. Untranslated keys use their English names.

### Smart home integration

The provided measurement data can be used in Domoticz automation rules for:

- Heat pump operation based on available solar surplus
- Hybrid heating system optimization
- Domestic hot water production
- Electric vehicle charging
- Intelligent electrical load management
- Increasing solar self-consumption
- Reducing grid electricity purchases

The plugin provides monitoring and measurement data. Automatic equipment control requires separate automation rules or dedicated control plugins.

### Important notes

- Complete energy balance calculations require a compatible grid electricity meter.
- All included inverters and the grid meter must belong to the same electrical measurement boundary.
- Self-consumption and self-sufficiency calculations are primarily intended for systems without battery storage.
- Active battery charging or discharging is excluded from ratio updates; no battery-specific energy balance is provided.
- Separately metered electrical circuits are not automatically included.
- Different measurement refresh intervals may cause temporary calculation discrepancies.
- Unsupported measurement points may display zero values.
- Without P1, the ratio devices display zero placeholders; an invalid configured external device leaves the previous ratios unchanged.
- Timeout is handled by Domoticz; successful updates clear it. A ratio without timeout does not necessarily represent a fresh measurement.
- External P1 and additional inverter devices do not change the Huawei production counter.
- Monthly and annual production values depend on available historical data.
- Compatibility may vary depending on the Huawei inverter model, firmware version and communication module.

### Related projects

- [Szélessáv Smart Home](https://www.szelessavmuhely.hu/en/szelessav_smarthome)
- [Solplanet Inverter Plugin](https://www.szelessavmuhely.hu/en/solplanet_inverter)
- [Fronius Inverter Extended](https://www.szelessavmuhely.hu/en/fronius_inverter)
- [P1 Energy Monitor](https://www.szelessavmuhely.hu/en/p1_energy_monitor)
- [Domoticz DSVT Heating and Cooling Control](https://www.szelessavmuhely.hu/en/heating_cooling_dhw_buffer)
- [Szélessáv GitHub repositories](https://github.com/szelessavalapitvany)

### Credits

This plugin builds upon previous community developments.

- **JWGracht** – Original Huawei inverter plugin
- **csutihu** – Further development of Huawei SUN2000 integration and Modbus communication
- **Szélessáv** – Extended energy monitoring, P1 integration, multiple inverter support, periodic production calculations, improved device management and multilingual support

Original projects:

- https://github.com/JWGracht/Domoticz-Huawei-Inverter
- https://github.com/csutihu/Domoticz-plugin-for-Huawei-SUN2000-Inverter

### Support and feedback

Bug reports, compatibility information, translation improvements and feature suggestions are welcome through GitHub Issues.

Please include the following information when reporting an issue:

- Domoticz version
- Plugin version
- Operating system
- Python version
- Huawei inverter model
- Inverter firmware version, if available
- huawei-solar version
- pymodbus version
- Relevant Domoticz log entries

Remove passwords and other sensitive information before submitting logs.

This plugin is an independent community development and is not an official Huawei product.

---

<a id="magyar"></a>

## Magyar

**1.3.0 verzió – 2026. december 28.**

A Huawei Inverter Extended egy Python-plugin a Domoticz otthonautomatizálási rendszerhez, amely lehetővé teszi a Huawei SUN2000 napelemes inverterek helyi monitorozását Modbus TCP kommunikáción keresztül.

A plugin a Szélessáv Közhasznú Alapítvány Szélessáv Okos Otthon projektjének része.

A működés helyi hálózaton történik, a normál monitorozáshoz nincs szükség Huawei FusionSolar felhőszolgáltatásra, internetkapcsolatra vagy gyártói felhasználói fiókra.

Az inverter monitorozása mellett a plugin támogatja a külső P1 okosmérők integrációját, a különböző gyártóktól származó inverterek együttes figyelembevételét és a kibővített energetikai számításokat.

### Weboldal és részletes dokumentáció

**[Huawei Inverter Extended – Szélessáv Okos Otthon](https://www.szelessavmuhely.hu/hu/huawei_inverter)**

### Kezelőfelület

![Huawei Inverter Extended Domoticz kezelőfelület](docs/dashboard.png)

### Főbb funkciók

- Helyi, felhőfüggetlen Modbus TCP kommunikáció
- Automatikus inverterazonosítás
- Pillanatnyi napelemes termelés
- Napi, havi és éves energiatermelés
- Automatikus kumulált energiaszámlálás a Domoticz segítségével
- Opcionális napi termelési előzményimport FusionSolar ZIP/XLSX jelentésekből
- Egy- és háromfázisú inverterek monitorozása
- Fázisonkénti feszültség- és áramerősségmérés
- PV1 és PV2 feszültség- és áramerősségmérés
- DC bemeneti teljesítmény
- Hatásos és meddő teljesítmény
- Inverter hatásfoka
- Belső hőmérséklet monitorozása
- Inverter üzemállapota és riasztásai
- Opcionális külső Domoticz P1 okosmérő támogatása
- HomeWizard P1 és ADA P1 kompatibilitás
- Több inverter támogatása
- Gyártófüggetlen energiamonitorozás
- P1-alapú hálózati vételezési és visszatáplálási adatok az energiamérleghez
- Saját felhasználási arány
- Önellátottsági arány
- 28 automatikusan létrehozott Domoticz-eszköz
- Nem támogatott mérési pontok és igazolt éjszakai készenlét kezelése
- Többnyelvű támogatás, 17 fordítási fájllal
- Beállítható adatfrissítési időköz

### Opcionális külső P1 mérő – gyártóspecifikus mérő nélkül

Az 1.3.0 verzió a többi Szélessáv inverterpluginhoz hasonló, gyártófüggetlen elven működik: a Huawei inverter a saját termelési és diagnosztikai adatokat, a Domoticz rendszerben már meglévő P1 mérő a hálózati vételezési és visszatáplálási teljesítményt biztosítja.

A Huawei Smart Power Sensor közvetlen lekérdezése és a gyári mérőre történő automatikus visszaállás megszűnt. Az inverter P1 mérő nélkül is monitorozható.

| Funkció | Csak inverter | Inverter + külső P1 |
|---|---|---|
| Napelemes termelés és kumulált energia | Igen | Igen |
| Villamos mérési adatok és diagnosztika | Igen | Igen |
| Napi, havi és éves termelés | Igen | Igen |
| Termelési előzmények importálása | Igen | Igen |
| Saját felhasználási arány | 0% helyettesítő érték | Számított |
| Önellátottsági arány | 0% helyettesítő érték | Számított |

A hálózati vételezés, visszatáplálás, háztartási fogyasztás és a helyben felhasznált napenergia a százalékos számítások bemeneti, illetve köztes értékei, nem külön létrehozott plugineszközök. A külső P1 mérő saját eszközei továbbra is rendelkezésre állnak.

Ha nincs P1 mérő beállítva, akár csak további inverterek szerepelnek a konfigurációban, a két százalékos eszköz 0%-ra frissül. Ez a nem használt funkció helyettesítő értéke, nem ténylegesen mért energiamérleg. Hibás konfigurált külső adatok esetén a plugin naplózza a hibát, megőrzi a korábbi százalékos értékeket, az inverter önálló lekérdezése pedig folytatódik.

### Több inverter támogatása

A plugin az energetikai számítások során képes figyelembe venni a Domoticz rendszerbe már integrált további napelemes inverterek termelését.

A további inverterek lehetnek Huawei, Solplanet, Fronius, SMA vagy bármely más gyártó termékei, amennyiben a termelési adatok megfelelő formában elérhetők a Domoticz JSON API-n keresztül.

A külső eszközök felismerése nem a gyártó, a hardvertípus vagy az eszköz altípusa alapján történik, hanem a rendelkezésre álló mérési adatmezők alapján.

A plugin automatikusan:

- Felismeri a kétirányú P1 okosmérőket.
- Felismeri az egyirányú inverter termelési eszközöket.
- Összegzi a megadott inverterek pillanatnyi AC termelését.
- Kiszűri az ismétlődő IDX-azonosítókat.
- Megakadályozza a saját inverter termelésének kétszeres beszámítását.

Az összesített termelést kizárólag a rendszerszintű energetikai számításokhoz használja.

A Huawei inverter saját termelési eszközei és történeti adatai függetlenek maradnak a további inverterek termelésétől.

### Külső P1 okosmérők támogatása

Kompatibilis integrációk:

- HomeWizard Wi-Fi P1 Meter
- HomeWizard Wi-Fi P1 Meter Extended
- ADA P1 Meter
- Egyéb kompatibilis kétirányú Domoticz energiamérők

A plugin közvetlenül a Domoticz JSON API-n keresztül olvassa ki a mérési adatokat.

A meglévő P1 integráció módosítása nem szükséges.

A lekérdezés a Domoticz JSON API `getdevices&rid=IDX` parancsával történik. P1 mérőnek a `Usage`, `UsageDeliv`, `Counter` és `CounterDeliv` mezőket tartalmazó eszköz minősül. További inverter esetén `Usage` és `CounterToday` vagy `Counter` szükséges, visszatáplálási mezők nélkül. Egyetlen kétirányú P1 mérő konfigurálható. A teljesítményértékek wattban kerülnek feldolgozásra.

### Energetikai számítások

A plugin az inverterek termelési és a hálózati mérési adatok alapján számítja ki a pillanatnyi energetikai mutatókat.

```text
Összes napelemes termelés =
    Huawei termelés + további inverterek termelése

Háztartási fogyasztás =
    Összes termelés + hálózati vételezés - visszatáplálás

Saját napelemes energiafelhasználás =
    Összes termelés - hálózati visszatáplálás

Saját felhasználási arány (%) =
    Saját felhasználás / összes termelés × 100

Önellátottsági arány (%) =
    Saját felhasználás / háztartási fogyasztás × 100
```

A plugin automatikusan kezeli a nullával történő osztást, ilyen esetben a kijelzett érték 0%.

#### Számítási példa

| Mérési adat | Érték |
|---|---:|
| Huawei inverter termelése | 3 000 W |
| További inverterek termelése | 2 000 W |
| Összes napelemes termelés | 5 000 W |
| Háztartási fogyasztás | 2 000 W |
| Hálózati vételezés | 0 W |
| Hálózati visszatáplálás | 3 000 W |
| Saját felhasználás | 2 000 W |
| Saját felhasználási arány | 40% |
| Önellátottsági arány | 100% |

A számítások pillanatnyi értékekre vonatkoznak, aktív akkumulátortöltés és -kisütés nélküli működés esetén. Aktív akkumulátoros üzemnél, illetve a támogatott akkumulátormérés hiányában az arányok nem kerülnek újraszámításra. A százalékos értékek 0–100% közé korlátozottak.

### Napi, havi és éves napelemes termelés

A fő termelési eszköz (Unit 1, Energia mérő) a Domoticz önszámláló üzemmódját használja (`EnergyMeterMode=1`). A plugin az inverter saját pillanatnyi AC teljesítményét adja át, ebből a Domoticz számolja a kumulált energiát és a napi termelést. A további inverterek termelése nem kerül bele ebbe az eszközbe.

A havi (Unit 42) és éves (Unit 43) termelés a Unit 1 eszközhöz rendelkezésre álló napi történeti adatok összege. Nem szükséges minden naphoz előzmény. A hiányzó napok FusionSolar jelentésekből pótolhatók. A plugin normál újraindítása nem nullázza a meglévő számlálót.

### FusionSolar termelési előzmények importálása

> [!IMPORTANT]
> **A történeti adatimporthoz ajánlott minimális Domoticz-verzió: 2025.2.** A Domoticz 2023.2 történeti API-jának hibája miatt az import felülírhatja az önszámláló kWh-eszköz aktuális értékét. A 2025.2 és 2026.4 forráskódjában ezt az írási hibát már javították. A teljes importfolyamat tesztelése ezeken az újabb verziókon még hátravan. A 2023.2 verzióban ne engedélyezd az importot; a normál monitorozáshoz nincs rá szükség.

Az opcionális adatimport a Huawei inverter hiányzó, lezárt napi termelési adatait a Domoticz JSON API-n keresztül pótolja, közvetlen SQLite-hozzáférés és további Python-csomag telepítése nélkül.

#### Jelentések előkészítése és importálása

1. A FusionSolar felületen exportáld a napi invertertermelési jelentéseket XLSX formátumban vagy XLSX fájlokat tartalmazó ZIP archívumban. Kizárólag **az adott inverterhez tartozó** jelentéseket használd, ne több inverter összevont termelését.
2. Indítsd el egyszer a plugint, hogy létrejöjjön az `import` könyvtár, vagy hozd létre kézzel a plugin könyvtárán belül.
3. Másold ide az XLSX vagy ZIP fájlokat. A ZIP csomagokat nem kell kézzel kicsomagolni.
4. A **Beállítás → Hardver** felületen válaszd ki a Huawei plugint, majd a **Data import / Adatimport** mezőt állítsd **Yes / Igen** értékre. Mentsd a beállítást, hogy a plugin újrainduljon.
5. A plugin a normál lekérdezés megkezdése előtt feldolgozza a fájlokat, ellenőrzi a Domoticz történeti adatait, kihagyja azokat a napokat, amelyekhez már van bejegyzés (a nulla értékűeket is), és kizárólag a hiányzó, lezárt napokat importálja. A mai és a jövőbeli napokat kihagyja.
6. Sikeres feldolgozás után a plugin megpróbálja automatikusan **No / Nem** értékre visszaállítani az importbeállítást. Ellenőrizd a Domoticz naplóját és a Unit 1 történeti grafikonját. Ha az import bekapcsolva maradt, állítsd vissza kézzel.

A támogatott napi jelentésfejlécek:

| Magyar | Angol |
|---|---|
| Statisztikai idő | Statistical time |
| Inverter hozama (kWh) | Inverter yield (kWh) |
| Teljes hozam (kWh) | Total yield (kWh) |

A dátum formátuma YYYY-MM-DD. A magyar és angol jelentésfejlécek támogatottak. Az azonos ismétlődő adatok összevonásra kerülnek, az egymásnak ellentmondó forrásadatok hibát okoznak. Az XLSX első munkalapja kerül feldolgozásra. Az ismételt import kihagyja a meglévő napokat, a forrásfájlokat nem törli.

Példa a könyvtárszerkezetre:

```text
Domoticz-Huawei-Inverter-Extended/
├── plugin.py
├── requirements.txt
├── huawei_translate_en.json
├── huawei_translate_hu.json
└── import/
    ├── termeles-2024.zip
    └── termeles-2025.xlsx
```

Az import a Unit 1 termelési előzményeit tölti fel. Nem rekonstruálja a P1 előzményeket, a pillanatnyi mérési adatokat vagy a két százalékos eszköz történeti értékeit. A havi és éves termelés a következő normál frissítési ciklusokban a rendelkezésre álló napi adatokból számolódik. Az első import előtt készíts biztonsági másolatot a Domoticz adatbázisáról, utána ellenőrizd a napi előzményeket és az önszámláló aktuális értékét is. A napi előzmények importja önmagában nem garantálja az inverter gyári élettartam-számlálójával való egyezést.

### Automatikus eszközkezelés

Induláskor mind a 28 eszköz létrejön, ha még nem létezik. Az új numerikus eszközök kezdőértéke nulla, a szövegeseké „-”. A már meglévő eszközök normál újraindításkor nem inicializálódnak újra.

![Huawei Inverter Extended Domoticz eszközök](docs/devices.png)

| Unit | Eszköz |
|---|---|
| 1 | Energia mérő – AC teljesítmény és automatikusan számlált energia |
| 4 | Belső hőmérséklet |
| 5 | DC bemeneti teljesítmény |
| 7 | Meddő teljesítmény |
| 8 | Inverter hatásfoka |
| 9–11 | L1–L3 feszültség |
| 12–14 | L1–L3 áramerősség |
| 15–16 | PV1–PV2 feszültség |
| 17–18 | PV1–PV2 áramerősség |
| 19 | Visszatáplálás-gátló modul hőmérséklete |
| 20–22 | Inverter L1–L3 modul hőmérséklete |
| 23–25 | Inverter típusa, sorozatszáma, névleges teljesítménye |
| 26–27 | Eszközállapot, riasztás |
| 36–37 | Saját felhasználási arány, önellátottsági arány |
| 42–43 | Havi és éves energia |

A fő energiamérő és a két százalékos eszköz létrehozáskor kedvencnek lesz jelölve. A bizonyítottan nem támogatott numerikus regiszterek és nem használt fázisok nulla értékkel kezelhetők. Sikeres frissítéskor az időtúllépési állapot törlődik, tényleges kommunikációs hiba esetén nem kerül mesterséges nulla mérési adat az eszközökre. A deaktivált eszközöket a plugin nem aktiválja automatikusan újra.

### Éjszakai készenléti működés

Ha az inverter igazolt, besugárzás nélküli, akkumulátormentes készenléti állapotot jelzett, majd ugyanazon az éjszakán elérhetetlenné válik, a pillanatnyi napelemes termelés és az érintett teljesítmény- és áramértékek nullára frissülnek, a többi mérés és a kumulált számláló megmarad. A külső P1 mérő lekérdezése ettől függetlenül folytatódik, és érvényes energiamérleg esetén a további inverterek termelése is figyelembe vehető. A nappali kommunikációs hiba és a nem igazolt éjszakai elérhetetlenség nem minősül normál készenlétnek.

### Rendszerkövetelmények

- Python plugin támogatással rendelkező Domoticz rendszer; adatimporthoz ajánlott a 2025.2 vagy újabb verzió
- Kompatibilis Huawei SUN2000 napelemes inverter
- Engedélyezett helyi Modbus TCP kommunikáció
- Helyi hálózati hozzáférés az inverterhez vagy kommunikációs modulhoz
- Python 3.11 vagy újabb, a kiválasztott könyvtárakkal kompatibilis verzió
- Python pip
- Git
- Kompatibilis huawei-solar és pymodbus Python-könyvtárak

#### Támogatott Python-könyvtárverziók

| huawei-solar | pymodbus |
|---|---|
| 2.4.0 | 3.8.x |
| 2.4.5 | 3.8.x |
| 2.5.0 | 3.11.x |

A plugin a felsorolt huawei-solar 2.x verziókhoz készült.

A mellékelt `requirements.txt` fájl az ajánlott függőségi verziókat tartalmazza:

```text
huawei-solar==2.5.0
pymodbus==3.11.4
```

### Telepítés

> [!IMPORTANT]
> **Kötelező Python-függőségek**
>
> A Solplanet és Fronius inverter pluginokkal ellentétben a Huawei Inverter Extended működéséhez további Python-könyvtárak telepítése szükséges.
>
> A GitHub repository klónozása önmagában nem elegendő!
>
> A szükséges Python-könyvtárakat a plugin Domoticz hardverként történő hozzáadása előtt telepíteni kell.
>
> A függőségek hiányában a Domoticz nem tudja betölteni a plugint, és például az alábbi hibaüzenetet jelenítheti meg:
>
> `ModuleNotFoundError: No module named 'huawei_solar'`

#### 1. lépés – A plugin letöltése

Terminálban lépj be a Domoticz plugins könyvtárába:

```bash
cd /path/to/domoticz/plugins
git clone https://github.com/szelessavalapitvany/Domoticz-Huawei-Inverter-Extended.git
```

A Szélessáv OpenWrt Okos Otthon rendszerben a plugins könyvtár jellemzően:

```bash
cd /lib/domoticz/plugins
git clone https://github.com/szelessavalapitvany/Domoticz-Huawei-Inverter-Extended.git
```

#### 2. lépés – A kötelező Python-függőségek telepítése

Lépj be az újonnan létrehozott plugin könyvtárába:

```bash
cd Domoticz-Huawei-Inverter-Extended
```

Telepítsd a szükséges Python-könyvtárakat:

```bash
python3 -m pip install -r requirements.txt
```

> [!IMPORTANT]
> A Python-könyvtárakat ugyanabba a Python-környezetbe kell telepíteni, amelyet a Domoticz a Python-pluginok futtatásához használ.
>
> Amennyiben a Domoticz virtuális Python-környezetet használ, a telepítési parancs végrehajtása előtt aktiváld azt.
>
> Docker konténerben futó Domoticz esetén a szükséges Python-könyvtáraknak a konténeren belül kell rendelkezésre állniuk.
>
> A pontos Python-környezet az alkalmazott platformtól és a Domoticz telepítési módjától függ.

#### 3. lépés – A telepítés ellenőrzése

```bash
python3 -c "from huawei_solar import AsyncHuaweiSolar; print('Import OK')"
```

A várt eredmény:

```text
Import OK
```

Az ellenőrző parancsot ugyanabban a Python-környezetben kell futtatni, amelyet a Domoticz használ.

#### 4. lépés – A Domoticz újraindítása

Indítsd újra a Domoticz szolgáltatást az adott operációs rendszernek megfelelő módon.

A Szélessáv OpenWrt Okos Otthon rendszerben:

```bash
/etc/init.d/domoticz restart
```

#### 5. lépés – A hardver hozzáadása

A Domoticz kezelőfelületén válaszd ki:

**Beállítások → Hardver**

Hardvertípus:

**Huawei Inverter Extended (modbus TCP/IP)**

Állítsd be az inverter kapcsolatát és az opcionális fogyasztásmérő paramétereit.

### Huawei inverter beállítása

A Huawei inverteren vagy annak kommunikációs modulján engedélyezni kell a helyi Modbus TCP kommunikációt.

A beállítás módja az inverter típusától, firmware-verziójától és a kommunikációs hardvertől függ.

Az alapértelmezett Modbus TCP port az 502-es port. Egyes konfigurációkban ettől eltérő port is használatos lehet.

A helyi hálózaton elérhető Modbus TCP szolgáltatások Nmap segítségével kereshetők meg:

```bash
nmap -p 502,6607 --open 192.168.1.0/24
```

A példában szereplő hálózati tartományt a saját helyi hálózatnak megfelelően kell módosítani.

Az inverter számára statikus DHCP-bérlet vagy állandó helyi IP-cím használata ajánlott.

**A Modbus TCP portot ne tedd közvetlenül elérhetővé az internet felől.**

### Domoticz hardverbeállítások

![Huawei Inverter Extended hardverbeállítások](docs/hardware.png)

A képernyőképek korábbi pluginverziót is ábrázolhatnak; az aktuális beállításokat az alábbi táblázat tartalmazza.

| Paraméter | Leírás | Alapérték |
|---|---|---|
| Domoticz IP Address | Domoticz szerver IP-címe | 127.0.0.1 |
| Domoticz HTTP Port | Domoticz HTTP-port | 8080 |
| Domoticz Username | Opcionális API-felhasználónév | Üres |
| Domoticz Password | Opcionális API-jelszó | Üres |
| Inverter IP Address | Az inverter vagy kommunikációs modul IP-címe | Kötelező |
| Modbus TCP Port, Slave ID | Modbus TCP port és Slave ID, vesszővel elválasztva | 502,1 |
| P1 or additional inverter IDX(s), comma-separated | Külső P1 mérő és további inverterek IDX-azonosítói | Üres |
| Data import / Adatimport | Hiányzó napi termelési előzmények importja induláskor | No / Nem |
| Update cycle minutes | Frissítési időköz percben | 1 |
| Logging Level | Naplózási szint | Normal |

### P1 okosmérő és további inverterek beállítása

A megfelelő Domoticz-eszközök IDX-azonosítóit vesszővel elválasztva kell megadni.

| Példa | Jelentés |
|---|---|
| Üres | Csak a Huawei inverter, P1 mérő nélkül |
| 433 | További inverter, P1 mérő nélkül |
| 376 | Külső P1 okosmérő |
| 376,433 | P1 mérő és egy további inverter |
| 376,433,520 | P1 mérő és két további inverter |
| 433,376 | További inverter és P1 mérő fordított sorrendben |

Az IDX-azonosítók sorrendje tetszőleges.

A plugin kiszűri az ismétlődő azonosítókat, valamint megakadályozza a saját termelési eszköz kétszeres beszámítását.

A táblázatban szereplő IDX-azonosítók kizárólag példák. A saját Domoticz rendszerben található eszközök tényleges azonosítóit kell használni.

### A plugin frissítése

Lépj be a meglévő plugin könyvtárába:

```bash
cd /path/to/domoticz/plugins/Domoticz-Huawei-Inverter-Extended
git pull
```

Amennyiben a szükséges Python-függőségek megváltoztak, telepítsd a frissített könyvtárakat:

```bash
python3 -m pip install -r requirements.txt
```

Ügyelj arra, hogy a Domoticz által használt Python-környezetben végezd el a telepítést.

A Szélessáv OpenWrt Okos Otthon rendszerben a plugin könyvtára jellemzően:

```bash
cd /lib/domoticz/plugins/Domoticz-Huawei-Inverter-Extended
git pull
```

A frissítés után indítsd újra a Domoticz szolgáltatást.

OpenWrt rendszerben:

```bash
/etc/init.d/domoticz restart
```

Frissítés előtt ajánlott biztonsági másolatot készíteni a Domoticz adatbázisáról.

#### Frissítés korábbi pluginverzióról az 1.3.0 verzióra

- Ellenőrizd az új közös Modbus TCP Port, Slave ID mezőt (például 502,1), az adatimportot pedig hagyd Nem állapotban, amíg nincs rá szükség.
- A külön napi/összesített termelési és a feleslegessé vált mérő/fogyasztási eszközök már nem jönnek létre. A 2, 3, 6, 28–35 és 38–41 Unit értékű régi eszközök frissítéskor megmaradhatnak; csak akkor töröld őket kézzel, ha már nincs rájuk szükség.
- A Unit 1 eszköz most önszámláló üzemmódot (EnergyMeterMode=1) igényel. A korábban kézzel számlált eszköz nem kerül automatikusan átalakításra; ellenőrizd a számlálási módját az új verzió indítása előtt. Ha újra létrehozod az eszközt, a régi törlésével a hozzá tartozó előzmények is elvesznek. Előtte készíts mentést.
- Az adatimport opcionális, nem helyettesíti a korábbi termelési eszköz megfelelő átállítását.

### Támogatott nyelvek

A mellékelt nyelvi csomag 17 nyelvet tartalmaz. A plugin a Domoticz nyelvi kódja alapján választja ki a fordítást, az alapértelmezett nyelv az angol. A választható nyelvek a Domoticz nyelvi beállításaitól is függnek.

| Nyelv | Kód |
|---|---|
| Angol | en |
| Magyar | hu |
| Német | de |
| Francia | fr |
| Holland | nl |
| Olasz | it |
| Spanyol | es |
| Portugál | pt |
| Lengyel | pl |
| Cseh | cs |
| Dán | da |
| Finn | fi |
| Japán | ja |
| Norvég | no |
| Orosz | ru |
| Svéd | sv |
| Kínai | zh |

A fordítási fájlok a plugin könyvtárában találhatók, `huawei_translate_<kód>.json` néven. Ha a korábbi ZIP csomag cseh fordításának neve `huawei_translate_cz.json`, nevezd át `huawei_translate_cs.json` névre a Domoticz nyelvi kódjának megfelelően. A hiányzó fordítási kulcsok angolul jelennek meg.

### Okosotthon-integráció

A plugin által biztosított mérési adatok felhasználhatók különböző Domoticz automatizálási feladatokhoz:

- Hőszivattyú működtetése napelemes többlet alapján
- Hibrid fűtési rendszerek optimalizálása
- Használati melegvíz előállítása
- Elektromos autó töltése
- Villamos fogyasztók intelligens vezérlése
- Saját napelemes energiafelhasználás növelése
- Hálózatból vásárolt villamos energia csökkentése

A plugin monitorozási és adatgyűjtési feladatot lát el. A berendezések automatikus vezérléséhez külön automatizálási szabályok vagy vezérlőpluginok szükségesek.

### Fontos tudnivalók

- A teljes energiamérleg meghatározásához kompatibilis hálózati fogyasztásmérő szükséges.
- Valamennyi figyelembe vett inverternek és a hálózati mérőnek ugyanahhoz az elektromos mérési határhoz kell tartoznia.
- A saját felhasználási és önellátottsági számítások elsősorban akkumulátor nélküli rendszerekre vonatkoznak.
- Aktív akkumulátortöltés és -kisütés esetén a százalékos eszközök nem frissülnek; külön akkumulátoros energiamérleg nincs.
- A külön mérővel rendelkező áramkörök nem kerülnek automatikusan bele az energiamérlegbe.
- Az eltérő adatfrissítési időpontok átmeneti számítási eltéréseket okozhatnak.
- A nem támogatott mérési pontok nulla értéket mutathatnak.
- P1 nélkül a százalékos eszközök nulla helyettesítő értéket mutatnak; hibás konfigurált külső eszköz esetén megmaradnak a korábbi arányok.
- Az időtúllépést a Domoticz kezeli; sikeres frissítéskor törlődik. A Timeout hiánya önmagában nem jelent friss százalékos értéket.
- A külső P1 és további inverterek nem módosítják a Huawei saját termelési számlálóját.
- A havi és éves termelési adatok pontossága függ a rendelkezésre álló mérési előzményektől.
- A kompatibilitás az inverter típusától, firmware-verziójától és kommunikációs moduljától függhet.

### Kapcsolódó fejlesztések

- [Szélessáv Okos Otthon](https://www.szelessavmuhely.hu/hu/szelessav_okosotthon)
- [Solplanet Inverter plugin](https://www.szelessavmuhely.hu/hu/solplanet_inverter)
- [Fronius Inverter Extended](https://www.szelessavmuhely.hu/hu/fronius_inverter)
- [P1 energia monitor](https://www.szelessavmuhely.hu/hu/p1_energia_monitor)
- [Domoticz DSVT – Fűtés- és hűtésszabályozás](https://www.szelessavmuhely.hu/hu/futes,_hutes,_hmv,_puffer)
- [Szélessáv GitHub repositoryk](https://github.com/szelessavalapitvany)

### A fejlesztés előzményei

A plugin korábbi közösségi fejlesztésekre épül.

- **JWGracht** – Az eredeti Huawei inverter plugin fejlesztése
- **csutihu** – Huawei SUN2000 integráció és Modbus kommunikáció továbbfejlesztése
- **Szélessáv** – Kibővített energetikai monitorozás, P1 integráció, több inverter támogatása, időszakos termelési számítások, továbbfejlesztett eszközkezelés és többnyelvű támogatás

Eredeti projektek:

- https://github.com/JWGracht/Domoticz-Huawei-Inverter
- https://github.com/csutihu/Domoticz-plugin-for-Huawei-SUN2000-Inverter

### Hibajelentés és visszajelzés

A hibajelentéseket, kompatibilitási tapasztalatokat, fordítási javításokat és fejlesztési javaslatokat a GitHub Issues felületén várjuk.

Hibajelentés esetén kérjük megadni:

- Domoticz verziója
- Plugin verziója
- Operációs rendszer
- Python verziója
- Huawei inverter típusa
- Inverter firmware-verziója, amennyiben ismert
- huawei-solar verziója
- pymodbus verziója
- A kapcsolódó Domoticz naplóbejegyzések

A naplóbejegyzések közzététele előtt távolítsd el a jelszavakat és egyéb érzékeny adatokat.

A plugin független közösségi fejlesztés, nem a Huawei hivatalos terméke.

---

**Szélessáv Közhasznú Alapítvány / Szélessáv Public Benefit Foundation**

- Website: https://www.szelessavmuhely.hu
- GitHub: https://github.com/szelessavalapitvany

Local control. Open technologies. Cloud-independent smart home.

Helyi vezérlés. Nyílt technológiák. Felhőfüggetlen okosotthon.
