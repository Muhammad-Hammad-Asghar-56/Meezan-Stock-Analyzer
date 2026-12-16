"""Experimental ridge autoregression on consecutive trading-day log changes."""
from datetime import date, timedelta
import numpy as np

HOLIDAYS = {date(2026,12,25)}

def following(d):
    while True:
        d += timedelta(days=1)
        if d.weekday()<5 and d not in HOLIDAYS:
            return d

def predict(changes, steps):
    # Standardized single-lag ridge with intercept and penalty of ten observations.
    x, y = changes[:-1], changes[1:]
    dx = x - x.mean()
    denom = dx @ dx + 10*x.var()
    beta = np.clip(dx @ (y-y.mean()) / denom,-.9,.9) if denom else 0.
    intercept = y.mean()-beta*x.mean()
    last = changes[-1]
    path = []
    for _ in range(steps):
        last = intercept + beta*last
        path.append(last)
    return np.cumsum(path)

def forecast(rows,today,latest):
    if rows[-1]['report'] != latest:
        return {'reason':'This series is absent from the latest report.'}
    if len(rows)<35:
        return {'reason':f'Only {len(rows)} observations. At least 35 are needed.'}
    dates = [date.fromisoformat(r['date']) for r in rows]
    if (today-dates[-1]).days>7 or dates[-1]>today:
        return {'reason':'A recent valid price is needed.'}
    key = 'nav' if rows[-1]['nav'] is not None else 'bid'
    prices = np.array([r[key] for r in rows],dtype=float)
    if not np.all(np.isfinite(prices) & (prices>0)):
        return {'reason':'Incomplete price series.'}
    start = len(rows)-1
    while start and following(dates[start-1])==dates[start]:
        start-=1
    changes = np.diff(np.log(prices[start:]))
    if len(changes)<18:
        return {'reason':'Need 19 consecutive business-day prices.'}
    if np.count_nonzero(changes)<4:
        return {'reason':'Too little price movement. Distributions may be paid separately.'}
    targets=[]
    future=[]
    d=dates[-1]
    steps=0
    while len(targets)<5:
        d=following(d)
        future.append(d)
        steps+=1
        if d>today:
            targets.append(d.isoformat())
    # Refit at each origin using only prices available through that observation.
    errors=[]
    baseline=[]
    for i in range(8,len(changes)-steps+1):
        actual=np.cumsum(changes[i:i+steps])
        errors.append(np.abs(actual-predict(changes[:i],steps)))
        baseline.append(np.abs(actual[-1]))
    if len(errors)<5:
        return {'reason':'Too few complete validation windows.'}
    error=np.array(errors)
    mae=error[:,-1].mean()
    use_ridge=mae<np.mean(baseline)
    path=predict(changes,steps) if use_ridge else np.zeros(steps)
    if not use_ridge:
        error=np.array([np.abs(np.cumsum(changes[i:i+steps])) for i in range(8,len(changes)-steps+1)])
    spread=np.quantile(error,.8,axis=0)
    model='Ridge regression' if use_ridge else 'Unchanged price baseline'
    annual=None
    if rows[-1]['category']=='Money Market Fund':
        def accrual(index, days):
            rate=float(rows[index]['mtd'].strip('%'))/100
            return np.array([(t-dates[index]).days for t in days])*np.log1p(rate/365)
        try:
            annual=float(rows[-1]['mtd'].strip('%'))
            path=accrual(-1,future)
            history_errors=[]
            for i in range(8,len(changes)-steps+1):
                j=start+i
                estimate=accrual(j,dates[j+1:j+1+steps])
                history_errors.append(np.abs(np.cumsum(changes[i:i+steps])-estimate))
            spread=np.quantile(history_errors,.8,axis=0)
            if not np.isfinite(path).all() or not np.isfinite(spread).all():
                raise ValueError
        except (ValueError,AttributeError):
            return {'reason':'Missing annualized money market rate.'}
        model='Daily compounding'
    points=[]
    for i,day in enumerate(targets,steps-5):
        price=prices[-1]*np.exp(path[i])
        points.append(dict(date=day,price=price,gain=price-prices[-1],
            percent=100*np.expm1(path[i]),change=100*np.expm1(path[i]-(path[i-1] if i else 0)),
            low=price*np.exp(-spread[i]),high=price*np.exp(spread[i])))
    return dict(points=points,model=model,annual=annual,asOf=today.isoformat(),
                n=len(errors),history=len(changes)+1,steps=steps,ridge=float(mae*100),baseline=float(np.mean(baseline)*100))
