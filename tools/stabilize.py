"""Run an explicitly supplied CPU video processor. Always work on two verified input clips."""
import argparse
from contextlib import ExitStack
from dataclasses import asdict
import os
from pathlib import Path
import subprocess

from tools import compare, film, studio


def process(config, sources, folder, clip, cuts):
    ff, proc = str(config.ffmpeg), str(config.processor)
    if min(clip.width, clip.height) < 64:
        raise ValueError("防闪参考程序要求宽、高分别不小于 64。")
    dest = folder / "pending.mp4"
    cmd = [ff, "-nostdin", "-loglevel", "error", "-xerror", "-n"]
    to_rgb = ("scale=in_color_matrix=bt709:in_range=tv:out_range=full:"
              "flags=bicubic+accurate_rnd+full_chroma_int,format=bgra")
    pixels = cmd + ["-copyts", *compare.movie(sources[0]), *compare.movie(sources[1]),
                    "-filter_complex", (f"[0:v:0]{to_rgb}[a];[1:v:0]{to_rgb}[b];"
                                        "[a][b]hstack=inputs=2[v]"),
                    "-map", "[v]", "-an", "-sn", "-dn", "-c:v", "rawvideo", "-pix_fmt", "bgra", "-threads", "2",
                    "-fps_mode", "passthrough", "-f", "rawvideo", "pipe:1"]
    program = [proc, str(clip.width), str(clip.height), str(clip.frames), ",".join(map(str, cuts)),
               str(config.amount), "0" if config.control else "1"]
    movie = cmd + ["-f", "rawvideo", "-pixel_format", "bgra",
                   "-video_size", f"{clip.width}x{clip.height}", "-framerate", clip.rate,
                   "-i", "pipe:0", "-an", "-c:v", "libx264", *film.X264_PROOF, "-threads", "6",
                   "-vf", ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                           "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709"),
                   "-crf", "10", "-preset", "medium", "-fps_mode", "passthrough",
                   "-movflags", "+faststart", str(dest)]
    env = os.environ.copy()
    env.setdefault("OMP_NUM_THREADS", str(min(6, os.cpu_count() or 1)))
    # The only persistent video is encoded. Close our pipe handles so an early exit
    # downstream reaches the upstream writer, including on Windows.
    with ExitStack() as stack:
        children = []

        def child(args, name, stdin, stdout):
            errors = stack.enter_context((folder/(name+".log")).open("xb"))
            instance = subprocess.Popen(args, stdin=stdin, stdout=stdout, stderr=errors, env=env)
            children.append(instance)
            if hasattr(stdin, "close"):
                stdin.close()
            return instance

        try:
            a = child(pixels, "decode", subprocess.DEVNULL, subprocess.PIPE)
            b = child(program, "temporal", a.stdout, subprocess.PIPE)
            child(movie, "encode", b.stdout, subprocess.DEVNULL)
            status = [p.wait() for p in children]
            if any(status):
                raise ValueError(f"防闪处理未完成。检查 decode、temporal、encode 日志。退出码 {status}")
        finally:
            for instance in reversed(children):
                if instance.poll() is None:
                    instance.terminate()
                if instance.stdout:
                    instance.stdout.close()
                instance.wait()
    compare.agree(clip, compare.decode(ff, dest, folder / "check.log"))
    return dest


def run(config):
    sources = [config.base.expanduser().resolve(), config.candidate.expanduser().resolve()]
    config.processor = config.processor.expanduser().resolve()
    config.ffmpeg = config.ffmpeg.expanduser().resolve()
    if not all(x.is_file() for x in [config.ffmpeg, config.processor]):
        raise ValueError("请指定本机可信的 FFmpeg 和自行编译的 saki-temporal。")
    if any(not x.is_file() or x.suffix.lower() != ".mp4" for x in sources):
        raise ValueError("需要两份本地 MP4 文件。")
    if sources[0].samefile(sources[1]) or not 1 <= config.amount <= 100:
        raise ValueError("两路片源不能是同一文件。处理强度范围 1 至 100。")
    files = [*sources, config.processor, config.ffmpeg]
    hashes = list(map(studio.fingerprint, files))
    if hashes[0] == hashes[1]:
        raise ValueError("两路输入字节相同，没有需要防闪的变化。")
    verify = subprocess.run([str(config.processor), "--version"], capture_output=True,
                            stdin=subprocess.DEVNULL)
    if verify.returncode or verify.stdout.strip() != b"saki-temporal-v1":
        raise ValueError("参考处理程序版本不匹配。请从当前工程重新编译。")
    folder = studio.ROOT / "Artifacts" / ("temporal-" + film.stamp())
    folder.mkdir(parents=True)
    print(folder, flush=True)
    a, b = [compare.decode(config.ffmpeg, path, folder/f"probe-{i}.log")
            for i, path in enumerate(sources)]
    compare.agree(a, b)
    cuts = compare.cuts_list(config.cuts, a.frames)
    pending = process(config, sources, folder, a, cuts)
    if any(studio.fingerprint(x) != h for x, h in zip(files, hashes)):
        raise ValueError("运行期间片源或工具已改变。")
    result = folder / ("control.mp4" if config.control else "stabilized.mp4")
    pending.rename(result)
    film.save(folder/"temporal.json", {
        "schema": 1, "baseSha256": hashes[0], "candidateSha256": hashes[1],
        "processorSha256": hashes[2], "ffmpegSha256": hashes[3],
        "clip": asdict(a), "cuts": cuts, "amount": config.amount, "temporal": not config.control,
        "method": "CPU reference: additive difference only, bidirectional block matching"
                  if not config.control else "CPU reference: same colour conversion, no temporal pass",
        "audio": False, "timelineVerified": True, "contentAlignment": "unverified",
        "inspection": "pending", "file": result.name, "sha256": studio.fingerprint(result)})
    return result


def cli():
    p = argparse.ArgumentParser(description="只对两段同帧 MP4 的差值做离线防闪，导出无声对照。")
    p.add_argument("command", choices=["stabilize"])
    p.add_argument("--base", type=Path, required=True, help="原片")
    p.add_argument("--candidate", type=Path, required=True, help="处理后版本")
    p.add_argument("--ffmpeg", type=Path, required=True, help="本机可信 FFmpeg")
    p.add_argument("--processor", type=Path, required=True, help="自行编译的 saki-temporal")
    p.add_argument("--cuts", default="1", help="从 1 开始的镜头起始帧列表，例如 1,49")
    p.add_argument("--amount", type=int, default=100, help="附加效果百分比，1 至 100")
    p.add_argument("--control", action="store_true", help="相同转换、混合和编码，关闭时间滤波")
    print(run(p.parse_args()))
    return 0
