# -*- coding: utf-8 -*-
"""Python 2.7 worker executed by ArcMap's Python interpreter for arcmap-mcp."""

from __future__ import print_function, unicode_literals

import io
import json
import os
import sys
import traceback


COMMON_TOOL_ALIASES = {
    "clip": "Clip_analysis",
    "buffer": "Buffer_analysis",
    "intersect": "Intersect_analysis",
    "union": "Union_analysis",
    "erase": "Erase_analysis",
    "spatialjoin": "SpatialJoin_analysis",
    "project": "Project_management",
    "defineprojection": "DefineProjection_management",
    "dissolve": "Dissolve_management",
    "merge": "Merge_management",
    "append": "Append_management",
    "copyfeatures": "CopyFeatures_management",
    "addfield": "AddField_management",
    "calculatefield": "CalculateField_management",
    "select": "Select_analysis",
    "featureclasstofeatureclass": "FeatureClassToFeatureClass_conversion",
    "featureclasstoshapefile": "FeatureClassToShapefile_conversion",
    "rastertopolygon": "RasterToPolygon_conversion",
    "polygontoraster": "PolygonToRaster_conversion",
    "reclassify": "sa.Reclassify",
    "slope": "sa.Slope",
    "aspect": "sa.Aspect",
    "hillshade": "sa.Hillshade",
    "extractbymask": "sa.ExtractByMask",
    "zonalstatisticsastable": "sa.ZonalStatisticsAsTable",
}


def _safe_str(val):
    if val is None:
        return None
    if isinstance(val, unicode):  # noqa: F821
        return val
    if isinstance(val, str):
        return val.decode("utf-8", "replace")
    try:
        return unicode(val)  # noqa: F821
    except Exception:
        return str(val).decode("utf-8", "replace")


def _extent_to_dict(ext):
    if ext is None:
        return None
    return {
        "XMin": ext.XMin,
        "YMin": ext.YMin,
        "XMax": ext.XMax,
        "YMax": ext.YMax,
    }


def _sr_to_dict(sr):
    if sr is None:
        return None
    return {
        "name": _safe_str(getattr(sr, "name", None)),
        "factoryCode": getattr(sr, "factoryCode", None),
        "type": _safe_str(getattr(sr, "type", None)),
        "linearUnitName": _safe_str(getattr(sr, "linearUnitName", None)),
        "angularUnitName": _safe_str(getattr(sr, "angularUnitName", None)),
    }


def handle_check_env(_payload):
    import arcpy

    install_info = arcpy.GetInstallInfo()
    ext_names = [
        "Spatial",
        "3D",
        "Network",
        "GeoStats",
        "DataInteroperability",
        "Tracking",
        "Schematics",
    ]
    extensions = {}
    for name in ext_names:
        try:
            extensions[name] = _safe_str(arcpy.CheckExtension(name))
        except Exception as exc:
            extensions[name] = "Error: " + _safe_str(exc)

    return {
        "python_version": _safe_str(sys.version),
        "python_executable": _safe_str(sys.executable),
        "arcpy_path": _safe_str(arcpy.__file__),
        "product_license": _safe_str(arcpy.ProductInfo()),
        "install_info": {
            _safe_str(k): _safe_str(v) for k, v in install_info.items()
        },
        "extensions": extensions,
    }


def handle_inspect_mxd(payload):
    import arcpy

    mxd_path = payload["mxd_path"]
    if not os.path.isfile(mxd_path):
        raise IOError("MXD file not found: " + _safe_str(mxd_path))

    mxd = arcpy.mapping.MapDocument(mxd_path)
    try:
        data_frames = []
        for df in arcpy.mapping.ListDataFrames(mxd):
            layers_info = []
            for lyr in arcpy.mapping.ListLayers(mxd, "", df):
                lyr_entry = {
                    "name": _safe_str(lyr.name),
                    "longName": _safe_str(lyr.longName),
                    "visible": bool(lyr.visible),
                    "isGroupLayer": bool(lyr.isGroupLayer),
                    "isFeatureLayer": bool(lyr.isFeatureLayer),
                    "isRasterLayer": bool(lyr.isRasterLayer),
                    "isBroken": bool(lyr.isBroken),
                }
                if lyr.supports("DATASOURCE"):
                    try:
                        lyr_entry["dataSource"] = _safe_str(lyr.dataSource)
                    except Exception:
                        lyr_entry["dataSource"] = None
                if lyr.supports("DEFINITIONQUERY"):
                    try:
                        lyr_entry["definitionQuery"] = _safe_str(lyr.definitionQuery)
                    except Exception:
                        lyr_entry["definitionQuery"] = None
                layers_info.append(lyr_entry)

            df_entry = {
                "name": _safe_str(df.name),
                "scale": df.scale,
                "spatialReference": _sr_to_dict(df.spatialReference),
                "extent": _extent_to_dict(df.extent),
                "layerCount": len(layers_info),
                "layers": layers_info,
            }
            data_frames.append(df_entry)

        return {
            "mxd_path": _safe_str(mxd_path),
            "title": _safe_str(mxd.title),
            "author": _safe_str(mxd.author),
            "activeView": _safe_str(mxd.activeView),
            "relativePaths": bool(mxd.relativePaths),
            "dataFrameCount": len(data_frames),
            "dataFrames": data_frames,
        }
    finally:
        del mxd


def handle_describe_data(payload):
    import arcpy

    data_path = payload["data_path"]
    if not arcpy.Exists(data_path):
        raise IOError("Dataset does not exist: " + _safe_str(data_path))

    desc = arcpy.Describe(data_path)
    info = {
        "name": _safe_str(getattr(desc, "name", None)),
        "catalogPath": _safe_str(getattr(desc, "catalogPath", None)),
        "dataType": _safe_str(getattr(desc, "dataType", None)),
        "datasetType": _safe_str(getattr(desc, "datasetType", None)),
    }

    if hasattr(desc, "shapeType"):
        info["shapeType"] = _safe_str(desc.shapeType)
    if hasattr(desc, "spatialReference"):
        info["spatialReference"] = _sr_to_dict(desc.spatialReference)
    if hasattr(desc, "extent"):
        info["extent"] = _extent_to_dict(desc.extent)

    # Fields (for feature classes, shapefiles, tables, raster attribute tables)
    fields = []
    if hasattr(desc, "fields") and desc.fields:
        for f in desc.fields:
            fields.append({
                "name": _safe_str(f.name),
                "aliasName": _safe_str(f.aliasName),
                "type": _safe_str(f.type),
                "length": f.length,
                "isNullable": bool(f.isNullable),
            })
    info["fields"] = fields

    # Feature / row count
    dt = (info.get("dataType") or "").lower()
    if any(k in dt for k in ("feature", "shape", "table", "dbase")):
        try:
            info["featureCount"] = int(arcpy.GetCount_management(data_path).getOutput(0))
        except Exception:
            info["featureCount"] = None

    # Raster properties
    if "raster" in dt:
        raster_info = {}
        for attr in ("bandCount", "format", "pixelType", "compressionType",
                     "meanCellWidth", "meanCellHeight", "width", "height", "noDataValue"):
            if hasattr(desc, attr):
                val = getattr(desc, attr)
                raster_info[attr] = _safe_str(val) if isinstance(val, (str, unicode)) else val  # noqa: F821
        info["rasterInfo"] = raster_info

    return info


def _resolve_tool(arcpy, tool_name):
    raw = tool_name.strip()
    key = raw.lower().replace(" ", "").replace("-", "")
    resolved_name = COMMON_TOOL_ALIASES.get(key, raw)

    # Handle dotted names like "sa.Reclassify" or "analysis.Clip"
    if "." in resolved_name:
        parts = resolved_name.split(".")
        obj = arcpy
        for part in parts:
            obj = getattr(obj, part)
        return obj, resolved_name

    if hasattr(arcpy, resolved_name):
        return getattr(arcpy, resolved_name), resolved_name

    # Try common suffixes if user passed bare tool name
    for suffix in ("_analysis", "_management", "_conversion", "_cartography", "_3d", "_sa"):
        candidate = raw + suffix
        if hasattr(arcpy, candidate):
            return getattr(arcpy, candidate), candidate

    raise AttributeError(
        "ArcPy tool not found: " + _safe_str(tool_name)
        + ". Use full name like 'Clip_analysis', 'Buffer_analysis', 'Project_management', or 'sa.Reclassify'."
    )


def handle_run_tool(payload):
    import arcpy

    tool_name = payload["tool_name"]
    args = payload.get("args") or []
    kwargs = payload.get("kwargs") or {}
    overwrite = payload.get("overwrite_output", True)
    workspace = payload.get("workspace")
    extensions = list(payload.get("checkout_extensions") or [])

    arcpy.env.overwriteOutput = bool(overwrite)
    if workspace:
        arcpy.env.workspace = workspace

    tool_fn, resolved_name = _resolve_tool(arcpy, tool_name)

    if resolved_name.startswith("sa.") and "Spatial" not in extensions:
        extensions.append("Spatial")
    if resolved_name.endswith("_3d") and "3D" not in extensions:
        extensions.append("3D")

    checked_out = []
    try:
        for ext in extensions:
            status = arcpy.CheckExtension(ext)
            if status != "Available":
                raise RuntimeError("Extension '%s' is not available (status: %s)" % (ext, status))
            arcpy.CheckOutExtension(ext)
            checked_out.append(ext)

        # Convert kwargs keys to str for Python 2.7 **kwargs compatibility
        py2_kwargs = {str(k): v for k, v in kwargs.items()}
        res = tool_fn(*args, **py2_kwargs)

        # If Spatial Analyst returns a Raster object and output_raster was requested
        output_raster = payload.get("save_raster_to")
        if output_raster and hasattr(res, "save"):
            res.save(output_raster)
            result_str = _safe_str(output_raster)
        else:
            result_str = _safe_str(res)

        return {
            "tool": _safe_str(resolved_name),
            "result": result_str,
            "messages": _safe_str(arcpy.GetMessages()),
        }
    finally:
        for ext in checked_out:
            try:
                arcpy.CheckInExtension(ext)
            except Exception:
                pass


def handle_export_mxd(payload):
    import arcpy

    mxd_path = payload["mxd_path"]
    output_path = payload["output_path"]
    fmt = (payload.get("export_format") or "PDF").upper().strip()
    resolution = int(payload.get("resolution") or 300)
    data_frame_name = payload.get("data_frame")
    width = payload.get("width")
    height = payload.get("height")

    if not os.path.isfile(mxd_path):
        raise IOError("MXD file not found: " + _safe_str(mxd_path))

    out_dir = os.path.dirname(output_path)
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir)

    mxd = arcpy.mapping.MapDocument(mxd_path)
    try:
        df = "PAGE_LAYOUT"
        if data_frame_name:
            matches = arcpy.mapping.ListDataFrames(mxd, data_frame_name)
            if not matches:
                raise ValueError("Data frame not found: " + _safe_str(data_frame_name))
            df = matches[0]

        export_kwargs = {"resolution": resolution}
        if df != "PAGE_LAYOUT":
            if width:
                export_kwargs["df_export_width"] = int(width)
            if height:
                export_kwargs["df_export_height"] = int(height)

        if fmt == "PDF":
            arcpy.mapping.ExportToPDF(mxd, output_path, data_frame=df, **export_kwargs)
        elif fmt == "PNG":
            arcpy.mapping.ExportToPNG(mxd, output_path, data_frame=df, **export_kwargs)
        elif fmt in ("JPG", "JPEG"):
            arcpy.mapping.ExportToJPEG(mxd, output_path, data_frame=df, **export_kwargs)
        elif fmt in ("TIF", "TIFF"):
            arcpy.mapping.ExportToTIFF(mxd, output_path, data_frame=df, **export_kwargs)
        else:
            raise ValueError("Unsupported export format: %s (use PDF, PNG, JPG, or TIFF)" % fmt)

        return {
            "mxd_path": _safe_str(mxd_path),
            "output_path": _safe_str(output_path),
            "export_format": fmt,
            "resolution_dpi": resolution,
            "data_frame": _safe_str(data_frame_name) if data_frame_name else "PAGE_LAYOUT",
            "file_size_bytes": os.path.getsize(output_path) if os.path.isfile(output_path) else 0,
        }
    finally:
        del mxd


def handle_execute_script(payload):
    import arcpy

    code = payload["code"]
    workspace = payload.get("workspace")
    overwrite = payload.get("overwrite_output", True)

    arcpy.env.overwriteOutput = bool(overwrite)
    if workspace:
        arcpy.env.workspace = workspace

    namespace = {
        "__name__": "__main__",
        "arcpy": arcpy,
        "os": os,
        "sys": sys,
        "json": json,
        "result": None,
    }
    exec(compile(code, "<arcmap_mcp_script>", "exec"), namespace)

    res_val = namespace.get("result")
    try:
        json.dumps(res_val)
    except Exception:
        res_val = _safe_str(res_val)

    return {
        "result": res_val,
        "messages": _safe_str(arcpy.GetMessages()),
    }


HANDLERS = {
    "check_env": handle_check_env,
    "inspect_mxd": handle_inspect_mxd,
    "describe_data": handle_describe_data,
    "run_tool": handle_run_tool,
    "export_mxd": handle_export_mxd,
    "execute_script": handle_execute_script,
}


def main():
    real_stdout = sys.stdout
    buf = io.BytesIO()
    sys.stdout = buf

    try:
        raw_input = sys.stdin.read()
        if isinstance(raw_input, str):
            raw_input = raw_input.decode("utf-8")
        request = json.loads(raw_input)
        action = request.get("action")
        payload = request.get("payload") or {}

        handler = HANDLERS.get(action)
        if handler is None:
            raise ValueError("Unknown action: " + _safe_str(action))

        data = handler(payload)
        captured_stdout = buf.getvalue().decode("utf-8", "replace").strip()
        response = {
            "success": True,
            "data": data,
            "stdout": captured_stdout,
        }
    except Exception as exc:
        captured_stdout = buf.getvalue().decode("utf-8", "replace").strip()
        response = {
            "success": False,
            "error": _safe_str(exc),
            "traceback": _safe_str(traceback.format_exc()),
            "stdout": captured_stdout,
        }
    finally:
        sys.stdout = real_stdout

    out_json = json.dumps(response, ensure_ascii=False)
    if isinstance(out_json, unicode):  # noqa: F821
        out_json = out_json.encode("utf-8")
    real_stdout.write(out_json)
    real_stdout.flush()


if __name__ == "__main__":
    main()
