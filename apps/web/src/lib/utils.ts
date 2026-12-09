type ClassValue = string | number | false | null | undefined | ClassValue[];

export function cn(...args: ClassValue[]): string {
  const flatten = (val: ClassValue): string[] => {
    if (!val) return [];
    if (Array.isArray(val)) return val.flatMap(flatten);
    return [String(val)];
  };
  return args.flatMap(flatten).join(" ");
}
