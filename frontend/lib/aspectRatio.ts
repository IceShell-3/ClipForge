export const ASPECT_RATIO_DIMENSIONS: Record<string, [number, number]> = {
  "9:16": [1080, 1920],
  "16:9": [1920, 1080],
  "1:1": [1080, 1080],
  "4:5": [1080, 1350],
};

export function aspectDimensions(aspectRatio: string): [number, number] {
  return ASPECT_RATIO_DIMENSIONS[aspectRatio] ?? [1080, 1920];
}