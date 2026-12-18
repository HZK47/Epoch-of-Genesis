"""Heap size and garbage-collector flags per performance preset (PERF-001, PERF-003, AD-075).

Pure data and one function; the launcher profile writer and the server install read it.
"""

# preset -> heap in GB (the spec gives ranges for Ultra; the upper-middle value is used)
HEAP_GB = {'potato': 5, 'low': 8, 'medium': 10, 'high': 14, 'ultra': 28}

G1_FLAGS = ['-XX:+UseG1GC', '-XX:+UseStringDeduplication', '-XX:+ParallelRefProcEnabled', '-XX:MaxGCPauseMillis=200']
ZGC_FLAGS = ['-XX:+UseZGC', '-XX:+ZGenerational']
ZGC_FROM_GB = 24


def flags(preset, heap_gb=None):
    """JVM arguments for a preset: G1GC with string deduplication up to 16 GB heaps, generational ZGC from 24 GB.

    A heap between 17 and 23 GB is not covered by the spec and is rejected rather than guessed.
    """
    if heap_gb is None:
        try:
            heap_gb = HEAP_GB[preset]
        except KeyError:
            raise ValueError('unknown preset: %s' % preset) from None
    if heap_gb < 1:
        raise ValueError('heap must be at least 1 GB')
    if heap_gb <= 16:
        collector = G1_FLAGS
    elif heap_gb >= ZGC_FROM_GB:
        collector = ZGC_FLAGS
    else:
        raise ValueError('no flag set is specified for a %d GB heap (16 GB or less, or 24 GB and up)' % heap_gb)
    return ['-Xms%dG' % heap_gb, '-Xmx%dG' % heap_gb] + collector


if __name__ == '__main__':
    import sys
    print(' '.join(flags(sys.argv[1])))
