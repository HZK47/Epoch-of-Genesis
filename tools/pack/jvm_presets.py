"""Heap size and garbage-collector flags per performance preset (PERF-001, PERF-003, AD-075).

Pure data and one function; the launcher profile writer and the server install read it.
"""

# preset -> heap in GB (the spec gives ranges for Ultra; the upper-middle value is used)
HEAP_GB = {'potato': 5, 'low': 8, 'medium': 10, 'high': 14, 'ultra': 28}

# PERF-001 preset table (structure doc, performance presets). Ranges in the spec are kept as (low, high) pairs;
# render/simulation distance in chunks, lod_chunks is the Distant Horizons radius (0 = off), shaders is none/light/full.
PRESETS = {
    'potato': {'system_gb': 8, 'heap_gb': 5, 'render': (6, 6), 'simulation': (5, 5), 'lod_chunks': (0, 0),
               'shaders': 'none', 'texture_cap': 16, 'lite_profile': True},
    'low': {'system_gb': 16, 'heap_gb': 8, 'render': (8, 8), 'simulation': (6, 6), 'lod_chunks': (0, 0),
            'shaders': 'none', 'texture_cap': None, 'lite_profile': False},
    'medium': {'system_gb': 16, 'heap_gb': 10, 'render': (12, 12), 'simulation': (8, 8), 'lod_chunks': (32, 32),
               'shaders': 'none', 'texture_cap': None, 'lite_profile': False},
    'high': {'system_gb': 32, 'heap_gb': 14, 'render': (16, 16), 'simulation': (10, 10), 'lod_chunks': (64, 128),
             'shaders': 'light', 'texture_cap': None, 'lite_profile': False},
    'ultra': {'system_gb': 64, 'heap_gb': 28, 'render': (24, 32), 'simulation': (12, 12), 'lod_chunks': (256, 512),
              'shaders': 'full', 'texture_cap': None, 'lite_profile': False},
}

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
