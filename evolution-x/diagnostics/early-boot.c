/* Small, libc-free init for the SM-T515 diagnostic ramdisk. */
#include <asm-generic/unistd.h>
#include <linux/reboot.h>

#ifndef __NR_nanosleep
#define __NR_nanosleep 101 /* AArch64 Linux syscall number. */
#endif

#define AT_FDCWD (-100)
#define O_WRONLY 1
#define O_CREAT 64
#define O_TRUNC 512
#define MS_RDONLY 1
#define MS_NOSUID 2
#define MS_NODEV 4
#define MS_NOEXEC 8
#define EBUSY 16

struct timespec {
    long seconds;
    long nanoseconds;
};

static char buffer[65536];

static long call(long number, long a, long b, long c, long d, long e) {
    register long x8 asm("x8") = number;
    register long x0 asm("x0") = a;
    register long x1 asm("x1") = b;
    register long x2 asm("x2") = c;
    register long x3 asm("x3") = d;
    register long x4 asm("x4") = e;
    asm volatile("svc 0" : "+r"(x0) : "r"(x8), "r"(x1), "r"(x2), "r"(x3), "r"(x4) : "memory");
    return x0;
}

static long open_file(const char *path, long flags, long mode) {
    return call(__NR_openat, AT_FDCWD, (long)path, flags, mode, 0);
}

static long mount_fs(const char *device, const char *path, const char *type, long flags) {
    return call(__NR_mount, (long)device, (long)path, (long)type, flags, 0);
}

static void write_text(long fd, const char *text) {
    long length = 0;
    while (text[length]) {
        length++;
    }
    call(__NR_write, fd, (long)text, length, 0, 0);
}

static void write_result(long fd, const char *label, long value) {
    char number[24];
    int offset = sizeof(number);
    number[--offset] = '\0';
    number[--offset] = '\n';
    unsigned long magnitude = value < 0 ? (unsigned long)(-value) : (unsigned long)value;
    do {
        number[--offset] = '0' + magnitude % 10;
        magnitude /= 10;
    } while (magnitude);
    if (value < 0) {
        number[--offset] = '-';
    }
    write_text(fd, label);
    write_text(fd, number + offset);
}

static void log_file(long fd, const char *path) {
    write_text(fd, path);
    write_text(fd, "\n");
    long input = open_file(path, 0, 0);
    if (input < 0) {
        write_result(fd, "open returned ", input);
        return;
    }
    long count;
    while ((count = call(__NR_read, input, (long)buffer, sizeof(buffer), 0, 0)) > 0) {
        call(__NR_write, fd, (long)buffer, count, 0, 0);
    }
    call(__NR_close, input, 0, 0, 0, 0);
    write_text(fd, "\n");
}

void _start(void) {
    const struct timespec second = {1, 0};
    long proc = mount_fs("proc", "/proc", "proc", 0);
    long sys = mount_fs("sysfs", "/sys", "sysfs", 0);
    long dev = mount_fs("devtmpfs", "/dev", "devtmpfs", 0);
    long cache = -1;
    for (int second_elapsed = 0; second_elapsed < 20; second_elapsed++) {
        cache = mount_fs("/dev/mmcblk0p28", "/cache", "ext4", MS_NOSUID | MS_NODEV | MS_NOEXEC);
        if (!cache || cache == -EBUSY) {
            break;
        }
        call(__NR_nanosleep, (long)&second, 0, 0, 0, 0);
    }

    long fd = open_file("/cache/evo-earlyboot.log", O_WRONLY | O_CREAT | O_TRUNC, 0600);
    if (fd >= 0) {
        write_text(fd, "SM-T515 diagnostic init reached\n");
        write_result(fd, "proc mount returned ", proc);
        write_result(fd, "sysfs mount returned ", sys);
        write_result(fd, "devtmpfs mount returned ", dev);
        write_result(fd, "cache mount returned ", cache);
        log_file(fd, "/proc/cmdline");
        log_file(fd, "/proc/partitions");
        log_file(fd, "/proc/mounts");
        log_file(fd, "/sys/block/dm-0/dm/name");
        long root = mount_fs("/dev/dm-0", "/newroot", "ext4", MS_RDONLY);
        write_result(fd, "verified system mount returned ", root);
        if (!root) {
            long init = open_file("/newroot/system/bin/init", 0, 0);
            write_result(fd, "system init open returned ", init);
            if (init >= 0) {
                call(__NR_close, init, 0, 0, 0, 0);
            }
        }
        long count = call(__NR_syslog, 3, (long)buffer, sizeof(buffer), 0, 0);
        if (count > 0) {
            write_text(fd, "\nKernel log\n");
            call(__NR_write, fd, (long)buffer, count, 0, 0);
        }
        call(__NR_fsync, fd, 0, 0, 0, 0);
        call(__NR_close, fd, 0, 0, 0, 0);
        call(__NR_sync, 0, 0, 0, 0, 0);
    }

    call(__NR_reboot, LINUX_REBOOT_MAGIC1, LINUX_REBOOT_MAGIC2,
         LINUX_REBOOT_CMD_RESTART2, (long)"recovery", 0);

    const struct timespec minute = {60, 0};
    for (;;) {
        call(__NR_nanosleep, (long)&minute, 0, 0, 0, 0);
    }
}
