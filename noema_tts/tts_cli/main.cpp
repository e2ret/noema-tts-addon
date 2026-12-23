// Persistent stdin/stdout TTS worker for NOEMA TTS.
// Protocol:
//   Input  (stdin, one line per request): <voice>\t<text>\n  (voice can be empty for default)
//   Output (stdout):
//     4-byte uint32_t little-endian sample_rate
//     4-byte uint32_t little-endian pcm16_byte_length
//     <pcm16_byte_length> bytes of mono signed 16-bit PCM

#include "giga_edge/lib/model_layout/model_layout.h"
#include "giga_edge/lib/runtime_manager/runtime_manager.h"
#include "giga_edge/modules/tts/synthesized_audio.h"
#include "giga_edge/nodes/registration.h"

#include <algorithm>
#include <any>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <iostream>
#include <mutex>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

using namespace giga_edge;

void WriteU32LE(std::ostream& out, uint32_t v) {
  uint8_t b[4] = {
    static_cast<uint8_t>(v & 0xFFu),
    static_cast<uint8_t>((v >> 8) & 0xFFu),
    static_cast<uint8_t>((v >> 16) & 0xFFu),
    static_cast<uint8_t>((v >> 24) & 0xFFu),
  };
  out.write(reinterpret_cast<const char*>(b), 4);
}

int16_t FloatToPcm16(float s) {
  const float clamped = std::max(-1.0f, std::min(1.0f, s));
  return static_cast<int16_t>(clamped * 32767.0f);
}

} // namespace

int main(int argc, char** argv) {
  if (argc < 3) {
    std::fprintf(stderr, "Usage: %s <core_dir> <tts_part_dir>\n", argv[0]);
    return 2;
  }

  const std::string core_dir = argv[1];
  const std::string tts_part_dir = argv[2];
  EnsureNodesRegistered();

  RuntimePart core = ReadPart(core_dir, "core");
  std::vector<RuntimePart> parts = {ReadPart(tts_part_dir, "tts")};
  RuntimeManager manager(core, std::move(parts), EnvironmentsMap{}, {"tts"});
  if (const auto state = manager.InitialUpdateState(); !state.inactive_versions.empty()) {
    throw std::runtime_error("tts submodel failed to load");
  }
  auto runtime = manager.Model();

  std::mutex mu;
  std::condition_variable cv;
  std::vector<int16_t> pcm;
  int sample_rate = 24000;
  bool eos = false;
  bool audio_last = false;

  runtime->Subscribe<SynthesizedAudio>({}, "audio", [&](const SynthesizedAudio& audio, const std::any&) {
    std::lock_guard<std::mutex> lock(mu);
    if (audio.sample_rate > 0) {
      sample_rate = audio.sample_rate;
    }
    pcm.reserve(pcm.size() + audio.samples.size());
    for (float s : audio.samples) {
      pcm.push_back(FloatToPcm16(s));
    }
    if (audio.is_last) {
      audio_last = true;
      cv.notify_all();
    }
  });

  runtime->Subscribe<bool>({}, "is_eos", [&](const bool& is_eos, const std::any&) {
    if (is_eos) {
      std::lock_guard<std::mutex> lock(mu);
      eos = true;
      cv.notify_all();
    }
  });

  std::fprintf(stderr, "noema-tts-worker: ready\n");
  std::fflush(stderr);

  int32_t chunk_id = 0;
  std::string line;
  while (std::getline(std::cin, line)) {
    std::string voice;
    std::string text;
    const auto tab = line.find('\t');
    if (tab != std::string::npos) {
      voice = line.substr(0, tab);
      text = line.substr(tab + 1);
    } else {
      text = line;
    }

    {
      std::lock_guard<std::mutex> lock(mu);
      pcm.clear();
      eos = false;
      audio_last = false;
    }

    if (text.empty()) {
      WriteU32LE(std::cout, static_cast<uint32_t>(sample_rate));
      WriteU32LE(std::cout, 0);
      std::cout.flush();
      continue;
    }

    ++chunk_id;
    runtime->Push<std::string>({}, "text", text, chunk_id);
    runtime->Push<std::string>({}, "voice", voice, chunk_id);

    const auto deadline = std::chrono::steady_clock::now() + std::chrono::seconds(60);
    while (std::chrono::steady_clock::now() < deadline) {
      {
        std::unique_lock<std::mutex> lock(mu);
        if (eos && audio_last) {
          break;
        }
        cv.wait_for(lock, std::chrono::milliseconds(20), [&] { return eos && audio_last; });
        if (eos && audio_last) {
          break;
        }
      }
      ++chunk_id;
      runtime->Push<std::string>({}, "text", "", chunk_id);
      runtime->Push<std::string>({}, "voice", "", chunk_id);
    }

    std::vector<int16_t> out_pcm;
    int out_rate = 24000;
    {
      std::lock_guard<std::mutex> lock(mu);
      out_pcm.swap(pcm);
      out_rate = sample_rate;
    }

    const uint32_t byte_len = static_cast<uint32_t>(out_pcm.size() * sizeof(int16_t));
    WriteU32LE(std::cout, static_cast<uint32_t>(out_rate));
    WriteU32LE(std::cout, byte_len);
    if (byte_len > 0) {
      std::cout.write(reinterpret_cast<const char*>(out_pcm.data()), byte_len);
    }
    std::cout.flush();
  }

  return 0;
}
