// Linux serial adapter for the two STGS Uno endpoints.
#include "stgs/ApplicationPayload.hpp"
#include "stgs/FrameCodec.hpp"
#include "stgs/Replay.hpp"

#include <arpa/inet.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/ioctl.h>
#include <termios.h>
#include <unistd.h>

#include <array>
#include <charconv>
#include <chrono>
#include <csignal>
#include <iostream>
#include <optional>
#include <system_error>

namespace {
volatile std::sig_atomic_t stopped = 0;
void stop(int) { stopped = 1; }

void check(long result, const char* action) {
    if (result < 0) throw std::system_error(errno, std::generic_category(), action);
}

struct Descriptor {
    int fd;
    explicit Descriptor(int value) : fd(value) {}
    Descriptor(const Descriptor&) = delete;
    Descriptor& operator=(const Descriptor&) = delete;
    ~Descriptor() { if (fd >= 0) ::close(fd); }
};

// Each PC reads its own Uno USB serial link, not the radio directly.
void configure(int fd) {
    check(ioctl(fd, TIOCEXCL), "serial lock");
    termios t{};
    check(tcgetattr(fd, &t), "tcgetattr");
    cfmakeraw(&t);
    t.c_cflag &= ~static_cast<tcflag_t>(CSTOPB | CRTSCTS);
    t.c_cflag |= CLOCAL | CREAD;
    check(cfsetspeed(&t, B115200), "baud");
    check(tcsetattr(fd, TCSAFLUSH, &t), "tcsetattr");
}

uint16_t checksum(std::string_view data) {
    unsigned crc = 65535;
    for (char c : data) {
        crc ^= static_cast<unsigned>(static_cast<unsigned char>(c)) << 8;
        for (int bit = 0; bit < 8; ++bit)
            crc = ((crc << 1) ^ ((crc & 0x8000U) ? 0x1021U : 0U)) & 65535U;
    }
    return static_cast<uint16_t>(crc);
}

struct Sample { uint32_t seq, uptime, echo, ack; };

std::optional<Sample> parse(std::string_view s, char role) {
    if (s.size() < 3 || s[0] != role || s[1] != ',') return {};
    const auto crc = checksum(s.substr(0, s.rfind(',')));
    s.remove_prefix(2);
    std::array<uint32_t, 5> a{};
    for (size_t i = 0; i < a.size(); ++i) {
        const auto n = s.find(',');
        if ((n == s.npos) != (i == 4)) return {};
        const auto field = s.substr(0, n);
        const auto end = field.data() + field.size();
        auto [ptr, err] = std::from_chars(field.data(), end, a[i]);
        if (err != std::errc{} || ptr != end) return {};
        if (i != 4) s.remove_prefix(n + 1);
    }
    if (a[4] != crc || a[2] > 30000 || (role == 'T' ? a[3] > 1 : a[3] != 2)) return {};
    return Sample{a[0], a[1], a[2], a[3]};
}

class Sink {
    Descriptor udp{-1};
    sockaddr_in dest{};
    std::optional<stgs::FrameFileWriter> file;
    std::optional<Sample> last;
public:
    Sink(const char* path, bool live) {
        if (live) {
            udp.fd = socket(AF_INET, SOCK_DGRAM, 0);
            check(udp.fd, "socket");
            dest.sin_family = AF_INET;
            dest.sin_port = htons(9000);
            dest.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        }
        if (path) file.emplace(path);
    }

    void push(char role, Sample p) {
        using namespace std::chrono;
        const auto now = duration_cast<milliseconds>(system_clock::now().time_since_epoch()).count();
        std::string gap;
        if (last) {
            const uint32_t delta = p.seq - last->seq;
            if (delta == 0 && p.uptime == last->uptime) return;
            if (delta > 0 && delta < 0x80000000U && p.uptime - last->uptime < 0x80000000U)
                gap = std::to_string(delta - 1);
            else std::cerr << "sequence reset or reordered sample\n";
        }
        last = p;
        const bool valid = p.echo >= 116 && p.echo <= 23200;
        const std::string distance = valid ? std::to_string((p.echo * 10 + 29) / 58) : "";
        const std::string ack = role == 'T' ? std::to_string(p.ack) : "";
        const std::string quality = valid ? "ok" : (p.echo ? "range" : "timeout");
        std::cout << now << ',' << role << ',' << p.seq << ',' << p.uptime << ','
                  << p.echo << ',' << distance << ',' << quality << ',' << ack << ',' << gap << std::endl;
        if (!std::cout) throw std::runtime_error("CSV output failed");
        if (!file && udp.fd < 0) return;

        // Convert the compact hardware sample to the existing STGS protocol.
        stgs::TelemetryFrame f;
        f.satelliteId = 1;
        f.timestampMs = static_cast<uint64_t>(now);
        // STGS v1 requires numeric fields. Both remain zero (unmeasured).
        if (!valid || p.ack == 0) f.status = stgs::Status::Warning;
        f.payload = stgs::encodeTextMessagePayload({p.seq,
            std::string("HC-SR04 role=") + role + " mm=" + (valid ? distance : "NA") +
            " quality=" + quality + " echo_us=" + std::to_string(p.echo) +
            " uptime_ms=" + std::to_string(p.uptime) + " ack=" + (ack.empty() ? "NA" : ack) +
            " temp=NA batt=NA"});
        const auto bytes = stgs::encodeFrame(f);
        if (file) {
            file->writeFrame(bytes);
            file->flush();
        }
        if (udp.fd >= 0)
            check(sendto(udp.fd, bytes.data(), bytes.size(), 0,
                         reinterpret_cast<const sockaddr*>(&dest), sizeof(dest)), "sendto");
    }
};
}

int main(int argc, char** argv) try {
    if (argc < 3 || (std::string_view(argv[1]) != "tx" && std::string_view(argv[1]) != "rx")) {
        std::cerr << "Usage: stgs_uno tx|rx DEVICE [--udp] [--record FILE.stgf]\n";
        return 2;
    }
    const char role = argv[1][0] == 't' ? 'T' : 'R';
    const char* path = nullptr;
    bool live = false;
    for (int i = 3; i < argc; ++i) {
        if (std::string_view(argv[i]) == "--udp") live = true;
        else if (std::string_view(argv[i]) == "--record" && !path && i + 1 < argc) path = argv[++i];
        else throw std::runtime_error("invalid arguments");
    }
    Descriptor port(open(argv[2], O_RDONLY | O_NOCTTY | O_NONBLOCK));
    check(port.fd, argv[2]);
    configure(port.fd);
    Sink sink(path, live);
    std::signal(SIGINT, stop);
    std::signal(SIGTERM, stop);
    std::cout << "pc_ms,role,seq,uptime_ms,echo_us,distance_mm,quality,ack,missing" << std::endl;
    std::string line;
    bool overflow = false;
    pollfd event{port.fd, POLLIN, 0};
    while (!stopped) {
        int ready = poll(&event, 1, 200);
        if (ready < 0 && errno == EINTR) continue;
        check(ready, "poll");
        if (!ready) continue;
        if (!(event.revents & POLLIN)) throw std::runtime_error("serial disconnected");
        char buf[256];
        auto size = read(port.fd, buf, sizeof(buf));
        if (size < 0 && (errno == EAGAIN || errno == EINTR)) continue;
        check(size, "read");
        if (!size) throw std::runtime_error("serial EOF");
        for (char c : std::string_view(buf, static_cast<size_t>(size))) {
            if (c != '\n') {
                if (line.size() < 80) line += c;
                else overflow = true;
                continue;
            }
            if (!line.empty() && line.back() == '\r') line.pop_back();
            if (overflow) std::cerr << "oversized line\n";
            else if (line.starts_with('#')) std::cerr << line << '\n';
            else if (auto sample = parse(line, role)) sink.push(role, *sample);
            else std::cerr << "rejected serial line (format, role or CRC)\n";
            line.clear();
            overflow = false;
        }
    }
    return 0;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}
