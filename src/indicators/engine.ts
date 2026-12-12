import {
  ad, ao, atr, bb, bbw, bop, cmf, co, ichimokuCloud, kc, mfi, mmax, mmin, nvi, obv, psar, vwap,
} from 'indicatorts';

interface BarInput {
  symbol: string;
  dates: string[];
  open: number[];
  high: number[];
  low: number[];
  close: number[];
  volume: number[];
}

interface IndicatorOutput {
  symbol: string;
  dates: string[];
  bbUpper: (number | null)[];
  bbMiddle: (number | null)[];
  bbLower: (number | null)[];
  bbw: (number | null)[];
  bbwEma: (number | null)[];
  atr: (number | null)[];
  tr: (number | null)[];
  kcUpper: (number | null)[];
  kcMiddle: (number | null)[];
  kcLower: (number | null)[];
  dcUpper: (number | null)[];
  dcMiddle: (number | null)[];
  dcLower: (number | null)[];
  obv: (number | null)[];
  mfi: (number | null)[];
  cmf: (number | null)[];
  vwap: (number | null)[];
  bop: (number | null)[];
  psar: (number | null)[];
  psarTrend: (number | null)[];
  ao: (number | null)[];
  co: (number | null)[];
  ichimokuTenkan: (number | null)[];
  ichimokuKijun: (number | null)[];
  ichimokuSsa: (number | null)[];
  ichimokuSsb: (number | null)[];
  ichimokuLagging: (number | null)[];
  nvi: (number | null)[];
  ad: (number | null)[];
}

function compute(input: BarInput): IndicatorOutput {
  const { symbol, dates, open, high, low, close, volume } = input;

  const bbResult = bb(close, { period: 20 });
  const bbwResult = bbw(bbResult, { period: 90 });
  const atrResult = atr(high, low, close, { period: 14 });
  const kcResult = kc(high, low, close, { period: 20 });

  const dcUpperRaw = mmax(high, { period: 20 });
  const dcLowerRaw = mmin(low, { period: 20 });
  const dcMiddle = dcUpperRaw.map((u, i) => (u == null || dcLowerRaw[i] == null ? null : (u + dcLowerRaw[i]) / 2));

  const psarResult = psar(high, low, close);
  const ichimoku = ichimokuCloud(high, low, close);

  return {
    symbol,
    dates,
    bbUpper: bbResult.upper,
    bbMiddle: bbResult.middle,
    bbLower: bbResult.lower,
    bbw: bbwResult.width,
    bbwEma: bbwResult.widthEma,
    atr: atrResult.atrLine,
    tr: atrResult.trLine,
    kcUpper: kcResult.upper,
    kcMiddle: kcResult.middle,
    kcLower: kcResult.lower,
    dcUpper: dcUpperRaw,
    dcMiddle,
    dcLower: dcLowerRaw,
    obv: obv(close, volume),
    mfi: mfi(high, low, close, volume, { period: 14 }),
    cmf: cmf(high, low, close, volume, { period: 20 }),
    vwap: vwap(close, volume),
    bop: bop(open, high, low, close),
    psar: psarResult.psarResult,
    psarTrend: psarResult.trends,
    ao: ao(high, low),
    co: co(high, low, close, volume).coResult,
    ichimokuTenkan: ichimoku.tenkan,
    ichimokuKijun: ichimoku.kijun,
    ichimokuSsa: ichimoku.ssa,
    ichimokuSsb: ichimoku.ssb,
    ichimokuLagging: ichimoku.laggingSpan,
    nvi: nvi(close, volume),
    ad: ad(high, low, close, volume),
  };
}

function main(): void {
  let raw = '';
  process.stdin.setEncoding('utf8');
  process.stdin.on('data', (chunk: string) => {
    raw += chunk;
  });
  process.stdin.on('end', () => {
    try {
      const input = JSON.parse(raw) as BarInput;
      const n = input.close.length;
      for (const key of ['dates', 'open', 'high', 'low', 'close', 'volume'] as const) {
        if (input[key].length !== n) {
          throw new Error(`field "${key}" length mismatch`);
        }
      }
      const output = compute(input);
      process.stdout.write(JSON.stringify(output));
    } catch (err) {
      process.stderr.write(String(err));
      process.exit(1);
    }
  });
}

main();
