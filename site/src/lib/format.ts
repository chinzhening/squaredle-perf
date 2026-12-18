export function ms(value: number): string {
    return value.toFixed(2);
}

export function percent(ratio: number, signed = false): string {
    const text = `${(ratio * 100).toFixed(1)}%`;
    return signed && ratio > 0 ? `+${text}` : text;
}

/** A time in ms with three significant digits, so 0.0523 and 52.3 both read well. */
export function time(value: number | undefined): string {
    if (value === undefined) return '–';
    return value >= 100 ? value.toFixed(0) : value.toPrecision(3);
}
