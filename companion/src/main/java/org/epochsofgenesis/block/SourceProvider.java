package org.epochsofgenesis.block;

/** Something that can hand out Ars Nouveau Source; the Arcane Dynamo does not depend on Ars classes directly. */
public interface SourceProvider {
    /** Removes and returns up to {@code max} Source. */
    int extract(int max);
}
