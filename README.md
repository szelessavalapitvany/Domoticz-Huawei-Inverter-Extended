# Huawei Inverter Extended for Domoticz

[English](#english) | [Magyar](#magyar)

![Platform](https://img.shields.io/badge/Platform-Domoticz-blue)
![OpenWrt](https://img.shields.io/badge/OpenWrt-supported-blue)
![Python](https://img.shields.io/badge/Python-3-green)
![Communication](https://img.shields.io/badge/Communication-Modbus_TCP-orange)
![Languages](https://img.shields.io/badge/Languages-17-green)
![Cloud](https://img.shields.io/badge/Cloud-not_required-brightgreen)

<a id="english"></a>

## English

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
- Cumulative energy production
- Single-phase and three-phase inverter monitoring
- Individual phase voltage and current measurements
- PV1 and PV2 voltage and current monitoring
- DC input power
- Active and reactive power
- Inverter efficiency
- Internal temperature monitoring
- Inverter operating status and alarms
- Huawei Smart Power Sensor integration
- Optional external Domoticz P1 smart meter integration
- HomeWizard P1 and ADA P1 compatibility
- Multiple inverter support
- Manufacturer-independent energy monitoring
- Grid import and export monitoring
- Instantaneous household consumption
- Instantaneous solar self-consumption
- Self-consumption ratio
- Self-sufficiency ratio
- Automatic creation of 43 Domoticz devices
- Improved handling of unsupported measurement points
- Multilingual support with 17 languages
- Configurable data refresh interval

### Operation without a Huawei Smart Power Sensor

A dedicated Huawei Smart Power Sensor is not required for basic inverter monitoring.

For complete energy balance calculations, the plugin can use either a compatible Huawei Smart Power Sensor or an existing bidirectional P1 smart meter integrated into Domoticz.

| Feature | Inverter only | Huawei meter | External P1 |
|---|---|---|---|
| Solar production | Yes | Yes | Yes |
| Electrical measurements | Yes | Yes | Yes |
| MPPT monitoring | Yes | Yes | Yes |
| Inverter diagnostics | Yes | Yes | Yes |
| Grid import | No | Yes | Yes |
| Grid export | No | Yes | Yes |
| Household consumption | No | Yes | Yes |
| Solar self-consumption | No | Yes | Yes |
| Self-consumption ratio | No | Yes | Yes |
| Self-sufficiency ratio | No | Yes | Yes |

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
- HomeWizard P1 Extended
- ADA P1 Meter
- Other compatible Domoticz bidirectional electricity meters

The plugin retrieves measurement data directly through the Domoticz JSON API.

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

These calculations represent instantaneous operating conditions and are primarily intended for systems without battery energy storage.

### Monthly and annual production

The plugin provides separate devices for:

- Daily energy production
- Monthly energy production
- Annual energy production
- Cumulative energy production

Monthly and annual calculations use the historical measurement data available in Domoticz.

Complete historical records for every day of the current month or year are not required.

If historical data is incomplete, the calculated production may be lower than the actual energy generated during the selected period.

Existing cumulative energy counters are preserved when the plugin is restarted.

### Automatic device management

All measurement devices are automatically created when the plugin starts.

![Huawei Inverter Extended Domoticz Devices](docs/devices.png)

Confirmed unsupported measurement points, including unused phases and PV inputs, are updated with zero values without unnecessary timeout warnings.

Missing optional meter data does not prevent independent inverter monitoring and does not generate unnecessary timeout warnings.

If optional measurement data is unavailable, existing measurement values are preserved.

Actual inverter communication failures continue to be reported.

Devices manually disabled by the user are not automatically reactivated.

### Requirements

- Domoticz with Python plugin support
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

| Parameter | Description | Default |
|---|---|---|
| Domoticz IP Address | Domoticz server IP address | 127.0.0.1 |
| Domoticz HTTP Port | Domoticz HTTP port | 8080 |
| Domoticz Username | Optional API username | Empty |
| Domoticz Password | Optional API password | Empty |
| Inverter IP Address | Huawei inverter or communication module IP address | Required |
| Modbus TCP Port | Inverter Modbus TCP port | 502 |
| P1 or additional inverter IDX(s), comma-separated | External P1 meter and additional inverter device identifiers | Empty |
| Modbus Slave ID | Inverter Modbus device identifier | 1 |
| Update cycle minutes | Data refresh interval in minutes | 1 |
| Logging Level | Logging verbosity | Normal |

### P1 meter and additional inverter configuration

Enter the corresponding Domoticz device IDX identifiers separated by commas.

| Example | Description |
|---|---|
| Empty | Huawei inverter with optional native Huawei meter |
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

### Supported languages

The plugin supports automatic language selection based on the Domoticz language settings.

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
| Slovak | sk |
| Romanian | ro |

English is used as the fallback language.

Translation files are stored in the plugin directory.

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
- Battery charging and discharging must be considered separately for accurate energy balance calculations.
- Separately metered electrical circuits are not automatically included.
- Different measurement refresh intervals may cause temporary calculation discrepancies.
- Unsupported measurement points may display zero values.
- Unavailable optional meter data may result in previous or initial values being displayed.
- A device without a timeout warning does not necessarily indicate that fresh optional meter data is available.
- Changing the electricity meter data source may affect cumulative energy records.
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
- Kumulált energiatermelés
- Egy- és háromfázisú inverterek monitorozása
- Fázisonkénti feszültség- és áramerősségmérés
- PV1 és PV2 feszültség- és áramerősségmérés
- DC bemeneti teljesítmény
- Hatásos és meddő teljesítmény
- Inverter hatásfoka
- Belső hőmérséklet monitorozása
- Inverter üzemállapota és riasztásai
- Huawei Smart Power Sensor integráció
- Opcionális külső Domoticz P1 okosmérő támogatása
- HomeWizard P1 és ADA P1 kompatibilitás
- Több inverter támogatása
- Gyártófüggetlen energiamonitorozás
- Hálózati vételezés és visszatáplálás
- Pillanatnyi háztartási fogyasztás
- Pillanatnyi saját napelemes energiafelhasználás
- Saját felhasználási arány
- Önellátottsági arány
- 43 automatikusan létrehozott Domoticz-eszköz
- Nem támogatott mérési pontok továbbfejlesztett kezelése
- Többnyelvű támogatás, 12 nyelven
- Beállítható adatfrissítési időköz

### Működés Huawei Smart Power Sensor nélkül

Az inverter alapvető monitorozásához nincs szükség külön Huawei Smart Power Sensor fogyasztásmérőre.

A teljes energiamérleg meghatározásához a plugin kompatibilis Huawei fogyasztásmérőt vagy a Domoticz rendszerben már rendelkezésre álló kétirányú P1 okosmérőt használhat.

| Funkció | Csak inverter | Huawei mérő | Külső P1 |
|---|---|---|---|
| Napelemes termelés | Igen | Igen | Igen |
| Villamos mérési adatok | Igen | Igen | Igen |
| MPPT monitorozás | Igen | Igen | Igen |
| Inverterdiagnosztika | Igen | Igen | Igen |
| Hálózati vételezés | Nem | Igen | Igen |
| Hálózati visszatáplálás | Nem | Igen | Igen |
| Háztartási fogyasztás | Nem | Igen | Igen |
| Saját napelemes energiafelhasználás | Nem | Igen | Igen |
| Saját felhasználási arány | Nem | Igen | Igen |
| Önellátottsági arány | Nem | Igen | Igen |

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
- HomeWizard P1 Extended
- ADA P1 Meter
- Egyéb kompatibilis kétirányú Domoticz energiamérők

A plugin közvetlenül a Domoticz JSON API-n keresztül olvassa ki a mérési adatokat.

A meglévő P1 integráció módosítása nem szükséges.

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

A számítások a pillanatnyi üzemi állapotot jellemzik, és elsősorban akkumulátoros energiatároló nélküli rendszerekre vonatkoznak.

### Havi és éves napelemes termelés

A plugin külön Domoticz-eszközökön jeleníti meg:

- A napi energiatermelést
- A havi energiatermelést
- Az éves energiatermelést
- A kumulált energiatermelést

A havi és éves termelési számítások a Domoticz rendszerben rendelkezésre álló történeti mérési adatokat használják.

Nem szükséges, hogy az adott hónap vagy év minden napjához rendelkezésre álljon mérési előzmény.

Hiányos történeti adatok esetén a számított energiatermelés alacsonyabb lehet az adott időszakban ténylegesen megtermelt energiánál.

A plugin újraindításakor a meglévő kumulált energiaszámlálók megmaradnak.

### Automatikus eszközkezelés

A plugin induláskor automatikusan létrehozza az összes mérési eszközt.

![Huawei Inverter Extended Domoticz eszközök](docs/devices.png)

A bizonyítottan nem támogatott mérési pontokat, például a nem használt fázisokat és PV bemeneteket nulla értékkel frissíti, felesleges időtúllépési figyelmeztetések nélkül.

Az opcionális fogyasztásmérő adatainak hiánya nem akadályozza az inverter önálló monitorozását, és nem eredményez felesleges időtúllépési figyelmeztetéseket.

Hiányzó opcionális mérési adatok esetén a meglévő mérési értékek megmaradnak.

A tényleges inverter-kommunikációs hibák jelzése megmarad.

A felhasználó által deaktivált eszközöket a plugin nem aktiválja automatikusan újra.

### Rendszerkövetelmények

- Python plugin támogatással rendelkező Domoticz rendszer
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

| Paraméter | Leírás | Alapérték |
|---|---|---|
| Domoticz IP Address | Domoticz szerver IP-címe | 127.0.0.1 |
| Domoticz HTTP Port | Domoticz HTTP-port | 8080 |
| Domoticz Username | Opcionális API-felhasználónév | Üres |
| Domoticz Password | Opcionális API-jelszó | Üres |
| Inverter IP Address | Az inverter vagy kommunikációs modul IP-címe | Kötelező |
| Modbus TCP Port | Az inverter Modbus TCP portja | 502 |
| P1 or additional inverter IDX(s), comma-separated | Külső P1 mérő és további inverterek IDX-azonosítói | Üres |
| Modbus Slave ID | Az inverter Modbus eszközazonosítója | 1 |
| Update cycle minutes | Frissítési időköz percben | 1 |
| Logging Level | Naplózási szint | Normal |

### P1 okosmérő és további inverterek beállítása

A megfelelő Domoticz-eszközök IDX-azonosítóit vesszővel elválasztva kell megadni.

| Példa | Jelentés |
|---|---|
| Üres | Huawei inverter, opcionálisan saját Huawei mérővel |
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

### Támogatott nyelvek

A plugin automatikusan a Domoticz nyelvi beállításai alapján választja ki a megfelelő fordítást.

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
| Szlovák | sk |
| Román | ro |

Amennyiben az adott nyelv nem támogatott, a plugin angol nyelvet használ.

A fordítási fájlok a plugin könyvtárában találhatók.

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
- Akkumulátoros rendszereknél a pontos energiamérleghez külön figyelembe kell venni a töltési és kisütési teljesítményt.
- A külön mérővel rendelkező áramkörök nem kerülnek automatikusan bele az energiamérlegbe.
- Az eltérő adatfrissítési időpontok átmeneti számítási eltéréseket okozhatnak.
- A nem támogatott mérési pontok nulla értéket mutathatnak.
- Hiányzó opcionális mérőadatok esetén korábbi vagy kezdeti értékek jelenhetnek meg.
- Az időtúllépési figyelmeztetés hiánya önmagában nem jelenti azt, hogy az opcionális fogyasztásmérőtől friss mérési adat érkezett.
- Az energiamérő adatforrásának módosítása hatással lehet a kumulált energiaszámlálók előzményeire.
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
