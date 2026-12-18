export function ms(value: number): string {
    return value.toFixed(2);
}

export function percent(ratio: number, signed = false): string {
    const text = `${(ratio * 100).toFixed(1)}%`;
    return signed && ratio > 0 ? `+${text}` : text;
}
