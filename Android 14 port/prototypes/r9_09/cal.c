#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

// ARM32 model of the request layout actually emitted by the beta.
struct request {
  uint32_t size, version, type, body_size, cal_version, index, bytes;
  int fd;
};
_Static_assert(sizeof(struct request) == 32, "cal packet");
struct allocation {
  ino_t inode;
  size_t size;
  int fd;
};
static struct allocation slots[64][2];
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;
static unsigned live;
static int reject(int err) {
  printf("MODEL rejected calibration errno=%d\n", err);
  errno = err;
  return -1;
}
int ion_alloc_fd(int fd, size_t len, size_t align, unsigned mask,
                 unsigned flags, int *out) {
  if (!len || len > 16 * 1024 * 1024 || !out)
    return -EINVAL;
  int f = memfd_create("guest-ion", MFD_CLOEXEC);
  if (f < 0)
    return -errno;
  if (ftruncate(f, len)) {
    int e = errno;
    close(f);
    return -e;
  }
  *out = f;
  return 0;
}
static int transaction(unsigned req, const struct request *a) {
  if (!a || a->size != 32 || a->body_size != 16 || a->version != 0 ||
      a->type >= 64 || a->index >= 2)
    return reject(EINVAL);
  struct allocation *slot = &slots[a->type][a->index];
  struct stat st;
  if (req == 0xc00461c9u) {
    if (!slot->size || slot->fd != a->fd)
      return reject(ENOENT);
    *slot = (struct allocation){0};
    printf("MODEL release type=%u index=%u live=%u\n", a->type, a->index,
           --live);
    return 0;
  }
  if (fstat(a->fd, &st) || !S_ISREG(st.st_mode) || st.st_size <= 0 ||
      st.st_size > 16777216)
    return reject(EBADF);
  if (req == 0xc00461c8u) {
    if (slot->size)
      return reject(EEXIST);
    *slot = (struct allocation){st.st_ino, st.st_size, a->fd};
    printf("MODEL allocate type=%u index=%u capacity=%u live=%u\n", a->type,
           a->index, slot->size, ++live);
    return 0;
  }
  if (req != 0xc00461cbu)
    return reject(ENOTTY);
  if (!slot->size || slot->inode != st.st_ino || slot->fd != a->fd ||
      !a->bytes || a->bytes > slot->size)
    return reject(EINVAL);
  // Read actual shared bytes. Checksum only, no calibration content leaves
  // guest.
  uint32_t check = 2166136261u;
  unsigned char buf[4096];
  unsigned nz = 0;
  for (unsigned off = 0; off < a->bytes;) {
    unsigned n = a->bytes - off;
    if (n > sizeof(buf))
      n = sizeof(buf);
    if (pread(a->fd, buf, n, off) != (ssize_t)n)
      return reject(EIO);
    for (unsigned i = 0; i < n; i++) {
      nz += buf[i] != 0;
      check = (check ^ buf[i]) * 16777619u;
    }
    off += n;
  }
  if (!nz)
    return reject(ENODATA);
  printf("MODEL set type=%u index=%u bytes=%u nonzero=%u checksum=%08x\n",
         a->type, a->index, a->bytes, nz, check);
  return 0;
}
int calibration(unsigned req, const void *data) {
  pthread_mutex_lock(&lock);
  int r = transaction(req, data);
  pthread_mutex_unlock(&lock);
  return r;
}
