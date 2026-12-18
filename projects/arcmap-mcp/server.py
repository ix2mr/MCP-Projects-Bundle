"""Local MCP server wrapping ArcMap's Python 2.7 (arcpy) using FastMCP."""

from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

ARCMAP_PYTHON = os.environ.get(
    "ARCMAP_PYTHON_PATH", r"C:\Python27\ArcGIS10.8\python.exe"
)
WORKER_SCRIPT = str(Path(__file__).resolve().parent / "arcmap_worker.py")

mcp = FastMCP(
    "arcmap",
    instructions=(
        "Local MCP server for ArcMap (ArcGIS Desktop 10.x) powered by Python 2.7 arcpy. "
        "Supports inspecting environment/licenses, inspecting MXD projects, describing GIS datasets, "
        "running geoprocessing tools, exporting MXD maps to PDF/PNG/JPG/TIFF, and executing custom arcpy scripts."
    ),
)


async def _invoke_worker(
    action: str,
    payload: dict[str, Any] | None = None,
    timeout_seconds: int = 300,
) -> dict[str, Any]:
    """Run arcmap_worker.py under ArcMap's Python 2.7 interpreter and return parsed JSON."""
    if not Path(ARCMAP_PYTHON).is_file():
        return {
            "success": False,
            "error": f"ArcMap Python 2.7 interpreter not found at: {ARCMAP_PYTHON}",
        }

    request_bytes = json.dumps(
        {"action": action, "payload": payload or {}}, ensure_ascii=False
    ).encode("utf-8")

    try:
        proc = await asyncio.create_subprocess_exec(
            ARCMAP_PYTHON,
            WORKER_SCRIPT,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(input=request_bytes),
            timeout=timeout_seconds,
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        return {
            "success": False,
            "error": f"ArcMap worker timed out after {timeout_seconds} seconds.",
        }
    except Exception as exc:
        return {"success": False, "error": str(exc)}

    stdout_text = stdout_bytes.decode("utf-8", errors="replace").strip()
    stderr_text = stderr_bytes.decode("utf-8", errors="replace").strip()

    if not stdout_text:
        return {
            "success": False,
            "returncode": proc.returncode,
            "error": "No output returned from ArcMap Python 2.7 worker.",
            "stderr": stderr_text,
        }

    try:
        parsed = json.loads(stdout_text)
        if stderr_text:
            parsed["stderr"] = stderr_text
        return parsed
    except json.JSONDecodeError:
        return {
            "success": False,
            "returncode": proc.returncode,
            "error": "Failed to parse JSON output from ArcMap worker.",
            "stdout": stdout_text,
            "stderr": stderr_text,
        }


@mcp.tool()
async def arcmap_check_env(timeout_seconds: int = 120) -> dict[str, Any]:
    """Check ArcMap version, Python 2.7 interpreter, arcpy path, product license, and extensions."""
    return await _invoke_worker("check_env", {}, timeout_seconds=timeout_seconds)


@mcp.tool()
async def arcmap_inspect_mxd(
    mxd_path: str,
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Read an ArcMap .mxd project file and list all Data Frames, layers, and their data sources.

    Args:
        mxd_path: Full path to the .mxd file.
        timeout_seconds: Maximum execution time in seconds (default: 180s).
    """
    return await _invoke_worker(
        "inspect_mxd",
        {"mxd_path": mxd_path},
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
async def arcmap_describe_data(
    data_path: str,
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Inspect a GIS dataset (Shapefile, Feature Class, Table, or Raster) and return its type, CRS, extent, and fields.

    Args:
        data_path: Full path to the shapefile, geodatabase feature class, table, or raster.
        timeout_seconds: Maximum execution time in seconds (default: 180s).
    """
    return await _invoke_worker(
        "describe_data",
        {"data_path": data_path},
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
async def arcmap_run_tool(
    tool_name: str,
    args: list[Any] | None = None,
    kwargs: dict[str, Any] | None = None,
    workspace: str | None = None,
    overwrite_output: bool = True,
    checkout_extensions: list[str] | None = None,
    save_raster_to: str | None = None,
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    """Run an ArcPy geoprocessing tool in ArcMap (e.g. Clip, Buffer, Intersect, Project, Reclassify).

    Args:
        tool_name: Tool name or alias (e.g. "Clip", "Clip_analysis", "Buffer", "Intersect",
            "Project", "Dissolve", "Reclassify", "sa.Reclassify", "sa.Slope").
        args: Positional arguments list passed to the arcpy tool.
        kwargs: Optional keyword arguments dictionary passed to the arcpy tool.
        workspace: Optional arcpy.env.workspace path.
        overwrite_output: Set arcpy.env.overwriteOutput (default: True).
        checkout_extensions: Optional list of extensions to check out (e.g. ["Spatial", "3D"]).
            "Spatial" is automatically checked out for sa.* tools.
        save_raster_to: Optional output file path if the tool returns a Spatial Analyst Raster object (e.g. Reclassify).
        timeout_seconds: Maximum execution time in seconds (default: 600s).
    """
    return await _invoke_worker(
        "run_tool",
        {
            "tool_name": tool_name,
            "args": args or [],
            "kwargs": kwargs or {},
            "workspace": workspace,
            "overwrite_output": overwrite_output,
            "checkout_extensions": checkout_extensions or [],
            "save_raster_to": save_raster_to,
        },
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
async def arcmap_export_mxd(
    mxd_path: str,
    output_path: str,
    export_format: str = "PDF",
    resolution: int = 300,
    data_frame: str | None = None,
    width: int | None = None,
    height: int | None = None,
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    """Export an ArcMap .mxd layout or data frame directly to PDF, PNG, JPG, or TIFF at a given DPI.

    Args:
        mxd_path: Full path to the source .mxd file.
        output_path: Destination output file path (e.g. C:\\out\\map.pdf or C:\\out\\map.png).
        export_format: Export format: "PDF", "PNG", "JPG", or "TIFF" (default: "PDF").
        resolution: Output resolution in DPI (default: 300).
        data_frame: Optional specific Data Frame name. If omitted, exports the Page Layout.
        width: Optional export width in pixels (only when exporting a specific Data Frame).
        height: Optional export height in pixels (only when exporting a specific Data Frame).
        timeout_seconds: Maximum execution time in seconds (default: 600s).
    """
    return await _invoke_worker(
        "export_mxd",
        {
            "mxd_path": mxd_path,
            "output_path": output_path,
            "export_format": export_format,
            "resolution": resolution,
            "data_frame": data_frame,
            "width": width,
            "height": height,
        },
        timeout_seconds=timeout_seconds,
    )


@mcp.tool()
async def arcmap_execute_script(
    code: str,
    workspace: str | None = None,
    overwrite_output: bool = True,
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    """Execute custom Python 2.7 arcpy code inside ArcMap's Python environment and return outputs.

    The script has `arcpy`, `os`, `sys`, and `json` pre-imported. Assign to `result` to return
    a structured value in addition to printed stdout and arcpy messages.

    Args:
        code: Python 2.7 source code to execute.
        workspace: Optional arcpy.env.workspace path.
        overwrite_output: Set arcpy.env.overwriteOutput (default: True).
        timeout_seconds: Maximum execution time in seconds (default: 600s).
    """
    return await _invoke_worker(
        "execute_script",
        {
            "code": code,
            "workspace": workspace,
            "overwrite_output": overwrite_output,
        },
        timeout_seconds=timeout_seconds,
    )


if __name__ == "__main__":
    mcp.run()
