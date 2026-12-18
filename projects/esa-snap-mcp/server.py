"""Local MCP server wrapping ESA SNAP's gpt.exe using FastMCP."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from fastmcp import FastMCP

GPT_EXE = os.environ.get("SNAP_GPT_PATH", r"C:\Program Files\esa-snap\bin\gpt.exe")

mcp = FastMCP(
    "esa-snap-gpt",
    instructions=(
        "Local MCP server for ESA SNAP Graph Processing Tool (gpt.exe). "
        "Supports inspecting operators, reading/converting satellite products, "
        "running XML processing graphs, running individual operators, and exporting to GeoTIFF."
    ),
)


def _check_gpt_exists() -> str | None:
    if not Path(GPT_EXE).is_file():
        return f"SNAP gpt.exe not found at: {GPT_EXE}"
    return None


async def _run_gpt(
    args: list[str],
    timeout_seconds: int = 600,
    working_dir: str | None = None,
) -> dict[str, Any]:
    """Execute gpt.exe with the given arguments and return structured output."""
    err = _check_gpt_exists()
    if err:
        return {
            "success": False,
            "returncode": -1,
            "command": [GPT_EXE, *args],
            "stdout": "",
            "stderr": err,
        }

    cmd = [GPT_EXE, *args]
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=working_dir,
        )
        stdout_bytes, stderr_bytes = await asyncio.wait_for(
            proc.communicate(), timeout=timeout_seconds
        )
    except asyncio.TimeoutError:
        proc.kill()
        await proc.communicate()
        return {
            "success": False,
            "returncode": -1,
            "command": cmd,
            "stdout": "",
            "stderr": f"Command timed out after {timeout_seconds} seconds.",
        }
    except Exception as exc:
        return {
            "success": False,
            "returncode": -1,
            "command": cmd,
            "stdout": "",
            "stderr": str(exc),
        }

    stdout = stdout_bytes.decode("utf-8", errors="replace").strip()
    stderr = stderr_bytes.decode("utf-8", errors="replace").strip()
    return {
        "success": proc.returncode == 0,
        "returncode": proc.returncode,
        "command": cmd,
        "stdout": stdout,
        "stderr": stderr,
    }


@mcp.tool()
async def snap_help(
    operator: str | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Show SNAP GPT help, list all available operators, or inspect a specific operator.

    Args:
        operator: Optional operator name (e.g. "Read", "Write", "Subset", "Calibration",
            "Terrain-Correction"). If omitted, lists all installed operators and CLI options.
        timeout_seconds: Maximum time to wait for gpt.exe (default: 120s).
    """
    args = [operator, "-h"] if operator else ["-h"]
    return await _run_gpt(args, timeout_seconds=timeout_seconds)


@mcp.tool()
async def snap_list_formats(
    direction: str = "both",
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """List supported SNAP input and/or output formats using gpt.exe -iformat / -oformat.

    Args:
        direction: "input", "output", or "both" (default: "both").
        timeout_seconds: Maximum time to wait for gpt.exe (default: 120s).
    """
    if direction == "input":
        return await _run_gpt(["-iformat"], timeout_seconds=timeout_seconds)
    if direction == "output":
        return await _run_gpt(["-oformat"], timeout_seconds=timeout_seconds)

    in_res, out_res = await asyncio.gather(
        _run_gpt(["-iformat"], timeout_seconds=timeout_seconds),
        _run_gpt(["-oformat"], timeout_seconds=timeout_seconds),
    )
    return {
        "success": in_res["success"] and out_res["success"],
        "input_formats": in_res,
        "output_formats": out_res,
    }


@mcp.tool()
async def snap_read_product(
    input_path: str,
    output_path: str,
    output_format: str = "BEAM-DIMAP",
    input_format: str | None = None,
    copy_metadata: bool = True,
    timeout_seconds: int = 600,
) -> dict[str, Any]:
    """Read a satellite/EO product using SNAP's Read operator and write it out (e.g. BEAM-DIMAP).

    Useful for ingesting products (Sentinel-1/2/3, Landsat, etc.) into SNAP's native
    BEAM-DIMAP (.dim) format or validating that SNAP can read a dataset.

    Args:
        input_path: Path to the input product file or manifest (e.g. manifest.safe, .zip, .dim, .tif).
        output_path: Destination output path (e.g. C:\\data\\output.dim).
        output_format: Target SNAP format name (default: "BEAM-DIMAP").
        input_format: Optional explicit reader format name (e.g. "SENTINEL-1", "SENTINEL-2-MSI-10M").
        copy_metadata: Whether to copy product metadata (default: True).
        timeout_seconds: Maximum execution time in seconds (default: 600s).
    """
    if not Path(input_path).exists():
        return {"success": False, "returncode": -1, "stderr": f"Input path not found: {input_path}"}

    args = [
        "Read",
        f"-Pfile={input_path}",
        f"-PcopyMetadata={'true' if copy_metadata else 'false'}",
    ]
    if input_format:
        args.append(f"-PformatName={input_format}")
    args.extend(["-t", output_path, "-f", output_format])

    return await _run_gpt(args, timeout_seconds=timeout_seconds)


@mcp.tool()
async def snap_run_graph(
    graph_xml_path: str,
    parameters: dict[str, str] | None = None,
    named_sources: dict[str, str] | None = None,
    sources: list[str] | None = None,
    target_path: str | None = None,
    target_format: str | None = None,
    parallelism: int | None = None,
    cache_size: str | None = None,
    detailed_errors: bool = True,
    timeout_seconds: int = 1800,
) -> dict[str, Any]:
    """Run an ESA SNAP XML processing graph with gpt.exe.

    Args:
        graph_xml_path: Path to the SNAP XML graph file (.xml).
        parameters: Optional dictionary of graph parameters passed as -Pkey=value.
        named_sources: Optional dictionary of named source products passed as -Skey=path.
        sources: Optional list of source product paths passed as positional arguments.
        target_path: Optional target output file path (-t).
        target_format: Optional target output format (-f), e.g. "BEAM-DIMAP", "GeoTIFF-BigTIFF".
        parallelism: Optional number of CPU threads (-q).
        cache_size: Optional tile cache size (-c), e.g. "4G" or "2048M".
        detailed_errors: Pass -e for detailed error stack traces (default: True).
        timeout_seconds: Maximum execution time in seconds (default: 1800s).
    """
    if not Path(graph_xml_path).is_file():
        return {
            "success": False,
            "returncode": -1,
            "stderr": f"Graph XML file not found: {graph_xml_path}",
        }

    args: list[str] = [graph_xml_path]

    if detailed_errors:
        args.append("-e")
    if parallelism is not None:
        args.extend(["-q", str(parallelism)])
    if cache_size:
        args.extend(["-c", cache_size])
    if target_path:
        args.extend(["-t", target_path])
    if target_format:
        args.extend(["-f", target_format])
    if parameters:
        for key, value in parameters.items():
            args.append(f"-P{key}={value}")
    if named_sources:
        for key, value in named_sources.items():
            args.append(f"-S{key}={value}")
    if sources:
        args.extend(sources)

    return await _run_gpt(args, timeout_seconds=timeout_seconds)


@mcp.tool()
async def snap_export_geotiff(
    input_path: str,
    output_path: str,
    bigtiff: bool = True,
    write_entire_tile_rows: bool = True,
    timeout_seconds: int = 1200,
) -> dict[str, Any]:
    """Export a SNAP-readable product to GeoTIFF using gpt.exe Write operator.

    Args:
        input_path: Path to the source product (.dim, .zip, manifest.safe, etc.).
        output_path: Destination GeoTIFF file path (e.g. C:\\data\\result.tif).
        bigtiff: Use "GeoTIFF-BigTIFF" format if True (recommended for large rasters),
            otherwise standard "GeoTIFF" (default: True).
        write_entire_tile_rows: Optimize GeoTIFF writing by writing entire tile rows (default: True).
        timeout_seconds: Maximum execution time in seconds (default: 1200s).
    """
    if not Path(input_path).exists():
        return {"success": False, "returncode": -1, "stderr": f"Input path not found: {input_path}"}

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    format_name = "GeoTIFF-BigTIFF" if bigtiff else "GeoTIFF"

    args = [
        "Write",
        f"-Pfile={output_path}",
        f"-PformatName={format_name}",
        f"-PwriteEntireTileRows={'true' if write_entire_tile_rows else 'false'}",
        input_path,
    ]
    return await _run_gpt(args, timeout_seconds=timeout_seconds)


@mcp.tool()
async def snap_run_operator(
    operator: str,
    sources: list[str],
    target_path: str,
    target_format: str = "BEAM-DIMAP",
    parameters: dict[str, str] | None = None,
    parallelism: int | None = None,
    cache_size: str | None = None,
    timeout_seconds: int = 1800,
) -> dict[str, Any]:
    """Run any single SNAP GPT operator directly.

    Args:
        operator: SNAP operator name (e.g. "Subset", "BandMaths", "Calibration",
            "Resample", "Terrain-Correction", "Speckle-Filter").
        sources: List of source product paths.
        target_path: Output file path (-t).
        target_format: Output format (-f), default "BEAM-DIMAP" (or "GeoTIFF", "GeoTIFF-BigTIFF", "NetCDF4-CF").
        parameters: Optional operator parameters passed as -Pkey=value.
        parallelism: Optional number of CPU threads (-q).
        cache_size: Optional tile cache size (-c), e.g. "4G".
        timeout_seconds: Maximum execution time in seconds (default: 1800s).
    """
    args: list[str] = [operator]

    if parallelism is not None:
        args.extend(["-q", str(parallelism)])
    if cache_size:
        args.extend(["-c", cache_size])
    if parameters:
        for key, value in parameters.items():
            args.append(f"-P{key}={value}")

    args.extend(["-t", target_path, "-f", target_format])
    args.extend(sources)

    return await _run_gpt(args, timeout_seconds=timeout_seconds)


if __name__ == "__main__":
    mcp.run()
