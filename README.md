# حزمة سيرفرات MCP المحلية (GIS / Remote Sensing / Adobe / Capture)

تحتوي هذه الحزمة على ملف إعدادات **`mcp_config.json`** وجميع ملفات مشاريع سيرفرات **MCP (Model Context Protocol)** المحلية المبنية بلغة Python لربط **Antigravity** (أو أي عميل MCP مثل Claude Desktop) مع برامج نظم المعلومات الجغرافية والاستشعار عن بُعد والتصميم والمونتاج على نظام Windows.

---

## محتويات الحزمة

```text
MCP-Projects-Bundle/
├── setup_all.ps1                # سكربت التثبيت التلقائي الشامل لأي جهاز بضغطة واحدة
├── mcp_config.json              # نسخة مرجعية من ملف إعدادات MCP
├── README.md                    # هذا الدليل الشامل
└── projects/
    ├── esa-snap-mcp/            # سيرفر ESA SNAP (gpt.exe)
    ├── MCP-ArcGISPro/           # سيرفر وجسر ArcGIS Pro 3.x (متوافق مع 3.6+)
    ├── arcmap-mcp/              # سيرفر ArcMap 10.8 (Python 2.7 arcpy)
    ├── window-capture-mcp/      # سيرفر التقاط النوافذ والشاشة بدعم DPI
    └── premiere-mcp/            # سيرفر وجسر CEP لبرنامج Adobe Premiere Pro
```

> **ملاحظة:** تم استبعاد مجلدات `.venv` و `.git` و `__pycache__` من الملف المضغوط لتقليل الحجم وجعل الحزمة قابلة للنقل لأي جهاز، وسيقوم `setup_all.ps1` بإنشاء جميع البيئات وتوليد مسارات جهازك تلقائياً.

---

## التشغيل الفوري على أي جهاز Windows (أمر واحد فقط)

1. فك ضغط `MCP-Projects-Bundle.zip` في أي مجلد ثابت على جهازك (مثلاً `C:\MCP-Projects-Bundle`).
2. افتح **PowerShell** داخل مجلد `MCP-Projects-Bundle` وشغّل:
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\setup_all.ps1
   ```
3. سيقوم السكربت تلقائياً بـ:
   - تثبيت `uv` تلقائياً إذا لم يكن موجوداً على الجهاز.
   - إنشاء بيئات Python 3.12 وتثبيت جميع الحزم (`uv sync`) لكل السيرفرات الخمسة.
   - اكتشاف مسارات `uv` و `SNAP gpt.exe` و `ArcMap Python 2.7` على الجهاز الجديد تلقائياً.
   - تثبيت إضافة **Adobe Premiere Pro CEP Bridge** وتفعيل `PlayerDebugMode`.
   - توليد ملف `mcp_config.json` بمسارات جهازك الصحيحة ونسخه إلى `C:\Users\<YourUser>\.gemini\config\mcp_config.json` (مع أخذ نسخة احتياطية من الملف القديم إن وُجد).
4. أعد تحميل سيرفرات MCP (Refresh MCP) أو أعد تشغيل Antigravity — وستعمل جميع الأدوات فوراً!

---

## التثبيت اليدوي (اختياري)

1. **نظام التشغيل:** Windows 10 / 11.
2. **أداة `uv` لإدارة بايثون والحزم:**
   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```
3. **Python 3.12** (تقوم `uv` بتنزيله أو استخدامه تلقائياً).
4. **Node.js (`npx`)** — مطلوب فقط لسيرفر `illustrator`.
5. البرامج المثبتة على الجهاز حسب الحاجة (ESA SNAP، ArcGIS Pro، ArcMap 10.8، Adobe Premiere Pro، Adobe Illustrator، Adobe Photoshop).

---

## خطوات التثبيت السريع على أي جهاز

### 1) فك الضغط وإنشاء البيئات الافتراضية (`.venv`)
انسخ المجلدات الموجودة داخل `projects/` إلى مسار ثابت (مثلاً `C:\Users\<YourUser>\.gemini\antigravity\scratch\`)، ثم شغّل الأمر التالي داخل كل مشروع:

```powershell
# 1. ESA SNAP MCP
cd C:\Users\<YourUser>\.gemini\antigravity\scratch\esa-snap-mcp
uv sync --python 3.12

# 2. ArcGIS Pro MCP
cd C:\Users\<YourUser>\.gemini\antigravity\scratch\MCP-ArcGISPro
uv sync --python 3.12

# 3. ArcMap MCP
cd C:\Users\<YourUser>\.gemini\antigravity\scratch\arcmap-mcp
uv sync --python 3.12

# 4. Window Capture MCP
cd C:\Users\<YourUser>\.gemini\antigravity\scratch\window-capture-mcp
uv sync --python 3.12

# 5. Adobe Premiere Pro MCP
cd C:\Users\<YourUser>\.gemini\antigravity\scratch\premiere-mcp
uv sync --python 3.12
```

### 2) تثبيت ملف `mcp_config.json`
1. انسخ `mcp_config.json` إلى:
   - في **Antigravity:** `C:\Users\<YourUser>\.gemini\config\mcp_config.json`
2. تأكد من تحديث اسم المستخدم (`Admin`) ومسارات البرامج داخل `mcp_config.json` إذا اختلف المسار على جهازك.
3. أعد تحميل سيرفرات MCP (Refresh MCP) أو أعد تشغيل Antigravity.

---

## شرح كل سيرفر وطريقة التفعيل بالتفصيل

### 1. `esa-snap` — معالجة بيانات الاستشعار عن بُعد (ESA SNAP)
- **المجلد:** `projects/esa-snap-mcp/`
- **آلية العمل:** يغلف أداة سطر الأوامر `C:\Program Files\esa-snap\bin\gpt.exe` عبر `FastMCP`.
- **هل يحتاج تشغيل جسر داخل البرنامج؟** **لا** — يعمل مباشرة في الخلفية بدون الحاجة لفتح واجهة SNAP.
- **متغير البيئة:** `SNAP_GPT_PATH` (الافتراضي: `C:\Program Files\esa-snap\bin\gpt.exe`).
- **الأدوات المتوفرة (6 أدوات):**
  - `snap_help`: عرض جميع مشغلات SNAP (Operators) أو تفاصيل مشغل محدد.
  - `snap_list_formats`: عرض صيغ الإدخال والإخراج المدعومة.
  - `snap_read_product`: قراءة منتج فضائي (Sentinel/Landsat) وحفظه بصيغة SNAP (`BEAM-DIMAP`).
  - `snap_run_graph`: تشغيل ملف XML Graph مع دعم المعاملات (`-P`) والمصادر المسماة (`-S`) والخيوط (`-q`) والذاكرة المؤقتة (`-c`).
  - `snap_export_geotiff`: تصدير المنتج مباشرة إلى `GeoTIFF` أو `GeoTIFF-BigTIFF`.
  - `snap_run_operator`: تشغيل أي مشغل مفرد (مثل `Subset`, `Calibration`, `BandMaths`, `Terrain-Correction`).

---

### 2. `arcgis-pro` — التحكم المباشر في ArcGIS Pro 3.x (متوافق مع 3.6+)
- **المجلد:** `projects/MCP-ArcGISPro/`
- **آلية العمل:** بايثون خالص (بدون الحاجة لـ C# أو Add-In مُجمع). يتواصل سيرفر `arcgis_mcp_server.py` مع جسر يعمل داخل جلسة ArcGIS Pro الحية عبر ملفات IPC (`~/.arcgis_mcp/`) و Socket محلي.
- **هل يحتاج تشغيل جسر داخل البرنامج؟** **نعم (ضروري في كل جلسة).**

#### طريقة التفعيل داخل ArcGIS Pro:
**الطريقة الأسهل (باستخدام Toolbox جاهز `MCP_Bridge.pyt`):**
1. افتح **ArcGIS Pro** وافتح مشروعاً وخريطة نشطة.
2. من لوحة **Catalog** ← انقر بالزر الأيمن على **Toolboxes** ← اختر **Add Toolbox**.
3. حدد الملف:
   ```text
   <مسار_المشروع>\MCP-ArcGISPro\MCP_Bridge.pyt
   ```
4. افتح الـ Toolbox واضغط مرتين على أداة **Start MCP Bridge** ثم اضغط **Run**.
5. لإيقاف الجسر لاحقاً شغّل أداة **Stop MCP Bridge**، ولمعرفة حالته شغّل **MCP Bridge Status**.

**الطريقة البديلة (من نافذة Python داخل ArcGIS Pro):**
1. من تبويب **Analysis** ← اضغط **Python**.
2. نفّذ الكود التالي (مع تعديل المسار إذا لزم):
   ```python
   p = r"C:\Users\Admin\.gemini\antigravity\scratch\MCP-ArcGISPro\pro_bridge.py"
   exec(open(p).read(), {"__file__": p})
   ```
3. لإيقافه: `_bridge_active = False`.

- **الأدوات المتوفرة (32 أداة):**
  - **الاتصال والمشروع:** `ping`, `get_project_info`, `save_project`, `get_active_map_name`, `create_map`
  - **الطبقات:** `list_layers`, `add_vector_layer`, `add_raster_layer`, `remove_layer`, `zoom_to_layer`, `set_layer_visibility`
  - **البيانات ومساحة العمل:** `describe_data`, `list_directory`, `list_fields`, `get_layer_features`, `get_unique_values`, `set_workspace`, `get_workspace`, `list_feature_classes`, `list_rasters`, `list_tables`
  - **التحديد والتحرير:** `select_by_attribute`, `clear_selection`, `count_features`, `update_features`
  - **المعالجة والإخراج والنشر:** `run_geoprocessing`, `list_layouts`, `create_layout`, `export_layout`, `publish_web_layer`, `run_recipe`, `execute_python`

> **ملاحظة أمان (`hardening`):** عند التشغيل عبر `MCP_Bridge.pyt` يتم تفعيل طبقة الحماية تلقائياً (تعطيل `execute_python` وحظر أدوات الحذف مثل `Delete` افتراضياً). لتخصيصها انسخ `hardening/config.example.json` إلى `C:\Users\<YourUser>\.arcgis_mcp\config.json` وعدّله.

---

### 3. `arcmap` — أتمتة ArcMap 10.8 عبر Python 2.7 (`arcpy`)
- **المجلد:** `projects/arcmap-mcp/`
- **آلية العمل:** يعمل سيرفر `server.py` على Python 3.12 (`FastMCP`) ويستدعي ملف `arcmap_worker.py` تحت مفسّر Python 2.7 الخاص بـ ArcMap (`C:\Python27\ArcGIS10.8\python.exe`) عبر `subprocess` وتبادل JSON مشفر بـ UTF-8 (يدعم المسارات العربية).
- **هل يحتاج تشغيل جسر داخل البرنامج؟** **لا** — يعمل مباشرة في الخلفية بدون فتح ArcMap.
- **متغير البيئة:** `ARCMAP_PYTHON_PATH` (الافتراضي: `C:\Python27\ArcGIS10.8\python.exe`).
- **الأدوات المتوفرة (6 أدوات):**
  - `arcmap_check_env`: التحقق من إصدار ArcMap ومسار `arcpy` والترخيص وحالة الإضافات (`Spatial`, `3D`, إلخ).
  - `arcmap_inspect_mxd`: قراءة ملف `.mxd` وعرض جميع الـ Data Frames والطبقات ومسارات بياناتها.
  - `arcmap_describe_data`: فحص Shapefile / Feature Class / Table / Raster (النوع، نظام الإحداثيات، الامتداد، الحقول، عدد المعالم).
  - `arcmap_run_tool`: تشغيل أدوات المعالجة الجغرافية (مثل `Clip`, `Buffer`, `Intersect`, `Project`, `Reclassify`, `sa.Slope`) مع حجز الإضافات مثل `Spatial` تلقائياً.
  - `arcmap_export_mxd`: تصدير الـ Layout أو Data Frame محدد من `.mxd` إلى `PDF` أو `PNG` أو `JPG` أو `TIFF` بدقة DPI محددة.
  - `arcmap_execute_script`: تشغيل أي كود `arcpy` مخصص بلغة Python 2.7 وإرجاع المخرجات.

---

### 4. `window-capture` — التقاط نوافذ البرامج والشاشة بدقة عالية
- **المجلد:** `projects/window-capture-mcp/`
- **آلية العمل:** يفعّل `PER_MONITOR_AWARE_V2` DPI Awareness عبر `ctypes` مع استخدام `DwmGetWindowAttribute` لقص الظلال الوهمية، ويجلب النافذة للمقدمة عبر `AttachThreadInput + SetWindowPos` مع بديل تلقائي عبر Win32 `PrintWindow` لالتقاط البرنامج نفسه حتى لو كانت نافذة أخرى فوقه.
- **هل يحتاج تشغيل جسر داخل البرنامج؟** **لا** — يعمل مباشرة على نظام Windows.
- **الأدوات المتوفرة (3 أدوات):**
  - `list_open_windows`: عرض عناوين وأبعاد وحالة جميع النوافذ المفتوحة.
  - `capture_window`: البحث عن نافذة بجزء من اسمها (مثل `SNAP 14`, `ArcMap`, `ArcGIS Pro`, `Illustrator`) والتقاطها كـ `PNG`.
  - `capture_screen`: التقاط الشاشة كاملة (أو جميع الشاشات) كـ `PNG`.

---

### 5. `premiere` — التحكم في Adobe Premiere Pro عبر جسر CEP
- **المجلد:** `projects/premiere-mcp/`
- **آلية العمل:** يتكون من جزأين:
  1. سيرفر بايثون (`server.py` باستخدام `FastMCP`) يرسل الأوامر إلى `http://127.0.0.1:8787`.
  2. إضافة CEP داخل Premiere Pro (`cep-extension/com.premiere.mcp.bridge`) تشغّل خادم HTTP محلي (Node.js داخل CEP) وتنفّذ أوامر ExtendScript (`jsx/host.jsx`) مباشرة داخل البرنامج.
- **هل يحتاج تشغيل جسر داخل البرنامج؟** **نعم (ضروري).**

#### طريقة التثبيت والتفعيل داخل Adobe Premiere Pro:
1. شغّل سكربت التثبيت مرة واحدة عبر PowerShell (ينسخ الإضافة إلى `%APPDATA%\Adobe\CEP\extensions\com.premiere.mcp.bridge` ويفعّل `PlayerDebugMode = 1` لـ `CSXS.9` إلى `CSXS.12`):
   ```powershell
   powershell -ExecutionPolicy Bypass -File "C:\Users\Admin\.gemini\antigravity\scratch\premiere-mcp\install_cep.ps1"
   ```
2. افتح **Adobe Premiere Pro**.
3. من القائمة العلوية اختر:
   **Window → Extensions → Premiere MCP Bridge**
4. تأكد أن الحالة في اللوحة أصبحت **`Listening`** على العنوان `http://127.0.0.1:8787`.

- **الأدوات المتوفرة (14 أداة):**
  - **الاتصال والمشروع:** `premiere_ping`, `premiere_get_project_info`, `premiere_open_project`, `premiere_save_project`
  - **الوسائط والـ Sequences:** `premiere_import_media`, `premiere_list_sequences`, `premiere_create_sequence`, `premiere_set_active_sequence`
  - **الخط الزمني (Timeline):** `premiere_get_timeline_info`, `premiere_add_clip_to_timeline`, `premiere_add_marker`, `premiere_set_playhead`
  - **التصدير والبرمجة:** `premiere_export_sequence`, `premiere_execute_extendscript`

---

### 6. السيرفرات الإضافية الموجودة في `mcp_config.json` (تثبيت تلقائي / سحابي)
لا تحتاج ملفات مشروع محلية لأنها تُشغَّل تلقائياً عبر `npx` أو `uvx` أو رابط سحابي:

| السيرفر | طريقة التشغيل | طريقة التفعيل |
| :--- | :--- | :--- |
| **`illustrator`** | `npx -y illustrator-mcp-server@latest` | افتح **Adobe Illustrator** فقط (يتطلب وجود Node.js). |
| **`photoshop`** | `uvx photoshop-mcp-server` | افتح **Adobe Photoshop** فقط (يتطلب وجود `uvx`). |
| **`figma`** | سيرفر سحابي (`https://mcp.figma.com/mcp`) | تسجيل الدخول بحساب Figma من إعدادات Plugins/MCP. |
| **`browse`** | `browse.exe mcp` | أداة تصفح محلية مثبتة في `%USERPROFILE%\.local\bin\browse.exe`. |

---

## ملخص سريع: أي البرامج تحتاج تشغيل جسر يدوي؟

| السيرفر | يحتاج فتح البرنامج؟ | يحتاج تشغيل جسر (Bridge) داخل البرنامج؟ |
| :--- | :---: | :--- |
| **`esa-snap`** | لا | لا — يعمل مباشرة عبر `gpt.exe` |
| **`arcmap`** | لا | لا — يعمل مباشرة عبر Python 2.7 `arcpy` |
| **`window-capture`** | نعم (للبرنامج المراد تصويره) | لا — يعمل مباشرة على Windows |
| **`arcgis-pro`** | **نعم** | **نعم** — تشغيل **Start MCP Bridge** من `MCP_Bridge.pyt` |
| **`premiere`** | **نعم** | **نعم** — فتح لوحة **Window → Extensions → Premiere MCP Bridge** |
| **`illustrator`** | **نعم** | لا — يعمل تلقائياً عبر COM بمجرد فتح Illustrator |
| **`photoshop`** | **نعم** | لا — يعمل تلقائياً بمجرد فتح Photoshop |

---

## استكشاف الأخطاء الشائعة
- **السيرفر لا يظهر في الأدوات:** أعد تحميل سيرفرات MCP (Refresh) أو أعد تشغيل Antigravity بعد أي تعديل على `mcp_config.json`.
- **خطأ مسار غير موجود عند النقل لجهاز آخر:** تأكد من تحديث مسارات `C:\Users\Admin\...` داخل `mcp_config.json` وتشغيل `uv sync --python 3.12` داخل كل مشروع.
- **عدم اتصال `arcgis-pro`:** تأكد من وجود خريطة نشطة مفتوحة وتشغيل `Start MCP Bridge` من `MCP_Bridge.pyt`، ثم اختبر بأداة `ping`.
- **عدم ظهور لوحة `Premiere MCP Bridge`:** أعد تشغيل `install_cep.ps1` ثم أعد تشغيل Premiere Pro بالكامل.
