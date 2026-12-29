-- Step U: local INR simulation only. No hosted accounts, card details or external effects.
BEGIN;
SET LOCAL lock_timeout='2s';
SET LOCAL statement_timeout='10s';
DO $$ BEGIN
    IF current_setting('listen_addresses')<>'' OR inet_server_addr() IS NOT NULL THEN
        RAISE EXCEPTION 'Private socket only';
    END IF;
END $$;
CREATE ROLE of_sim_receipt LOGIN NOINHERIT CONNECTION LIMIT 2;
SET LOCAL ROLE of_platform_guard;

-- Enrollment dates are UTC dates. Never confirm a prior day's preview across midnight.
ALTER TABLE platform.review ALTER COLUMN expires SET DEFAULT least(clock_timestamp()+interval '2 minutes',
    date_trunc('day',transaction_timestamp(),'UTC')+interval '24 hours');
CREATE TABLE platform.subscription (
    account uuid PRIMARY KEY REFERENCES platform.account,
    phase text NOT NULL CHECK(phase IN ('trial','ready','open','current','grace','suspended','cancelled')),
    cycle integer NOT NULL DEFAULT 1 CHECK(cycle>0),
    today date NOT NULL, boundary date NOT NULL,
    tax_bps integer NOT NULL CHECK(tax_bps BETWEEN 0 AND 10000),
    fee_bps integer NOT NULL CHECK(fee_bps BETWEEN 0 AND 10000),
    grace_eligible boolean NOT NULL DEFAULT false,
    next_plan uuid REFERENCES platform.plan,
    next_cadence text CHECK(next_cadence IN ('monthly','annual')),
    CHECK((next_plan IS NULL)=(next_cadence IS NULL))
);
-- One durable local provisioning receipt. Does not create credentials or send mail.
CREATE TABLE platform.provisioned (
    account uuid PRIMARY KEY REFERENCES platform.subscription,
    recipient uuid NOT NULL REFERENCES platform.recipient,
    invitation uuid UNIQUE NOT NULL DEFAULT gen_random_uuid(),
    basis text NOT NULL CHECK(basis IN ('trial','paid','waived','credited')),
    created timestamptz NOT NULL DEFAULT clock_timestamp()
);
CREATE TABLE platform.meter (
    id uuid PRIMARY KEY, account uuid NOT NULL REFERENCES platform.subscription,
    cycle integer NOT NULL, category text NOT NULL CHECK(category IN ('AI','Voice','Messaging','Storage','API')),
    units integer NOT NULL CHECK(units<>0 AND abs(units)<=1000000),
    rate bigint NOT NULL CHECK(rate BETWEEN 1 AND 100000),
    rate_version integer NOT NULL DEFAULT 1, reversal uuid UNIQUE REFERENCES platform.meter,
    CHECK((units<0)=(reversal IS NOT NULL))
);
CREATE INDEX meter_period ON platform.meter(account,cycle);
CREATE TABLE platform.invoice (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), account uuid NOT NULL REFERENCES platform.subscription,
    cycle integer NOT NULL, plan_id uuid NOT NULL REFERENCES platform.plan, cadence text NOT NULL,
    issued date NOT NULL, renewal date NOT NULL,
    merchant text NOT NULL DEFAULT 'platform-simulation' CHECK(merchant='platform-simulation'),
    currency text NOT NULL DEFAULT 'INR' CHECK(currency='INR'),
    fee bigint NOT NULL CHECK(fee>=0), usage_fee bigint NOT NULL CHECK(usage_fee>=0),
    coupon_ref uuid, coupon_version uuid, coupon_duration text, coupon_cycle int, coupon_cycles int,
    percent numeric NOT NULL, discount bigint NOT NULL CHECK(discount BETWEEN 0 AND fee),
    tax_bps int NOT NULL, tax bigint NOT NULL CHECK(tax>=0), total bigint NOT NULL,
    CHECK(total=fee+usage_fee-discount+tax AND total>=0),
    UNIQUE(account,cycle), UNIQUE(account,id)
);
ALTER TABLE platform.coupon ADD COLUMN version_id uuid NOT NULL DEFAULT gen_random_uuid(), ADD COLUMN consumed integer NOT NULL DEFAULT 0 CHECK(consumed>=0);
-- A reviewed event request is not a receipt. An independent local peer verifies and delivers it.
CREATE TABLE platform.instruction (
    id uuid PRIMARY KEY, account uuid NOT NULL, invoice_id uuid NOT NULL,
    kind text NOT NULL CHECK(kind IN ('payment','failure','refund','dispute','release','chargeback','payout')),
    amount bigint NOT NULL, expected bigint NOT NULL, fee bigint NOT NULL DEFAULT 0 CHECK(fee>=0),
    created timestamptz NOT NULL DEFAULT clock_timestamp(),
    FOREIGN KEY(account,invoice_id) REFERENCES platform.invoice(account,id)
);
CREATE TABLE platform.receipt (
    id uuid PRIMARY KEY REFERENCES platform.instruction, event_id uuid UNIQUE NOT NULL,
    matched boolean NOT NULL, recorded timestamptz NOT NULL DEFAULT clock_timestamp()
);
-- Each positive transfer debits and credits exactly the same number of paise.
CREATE TABLE platform.journal (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(), account uuid NOT NULL, invoice_id uuid NOT NULL,
    source_id uuid NOT NULL, kind text NOT NULL, debit text NOT NULL, credit text NOT NULL,
    amount bigint NOT NULL CHECK(amount>0), recorded timestamptz NOT NULL DEFAULT clock_timestamp(),
    CHECK(debit<>credit), UNIQUE(source_id,kind),
    FOREIGN KEY(account,invoice_id) REFERENCES platform.invoice(account,id)
);
CREATE INDEX ledger_invoice ON platform.journal(account,invoice_id);
DO $$
DECLARE item text;
BEGIN
    FOREACH item IN ARRAY ARRAY['subscription','provisioned','meter','invoice','instruction','receipt','journal'] LOOP
        EXECUTE format('ALTER TABLE platform.%I ENABLE ROW LEVEL SECURITY',item);
        EXECUTE format('ALTER TABLE platform.%I FORCE ROW LEVEL SECURITY',item);
        EXECUTE format('CREATE POLICY read ON platform.%I FOR SELECT TO of_platform_guard USING(true)',item);
        EXECUTE format('CREATE POLICY append ON platform.%I FOR INSERT TO of_platform_guard WITH CHECK(true)',item);
    END LOOP;
END $$;
CREATE POLICY transition ON platform.subscription FOR UPDATE TO of_platform_guard USING(true) WITH CHECK(true);

CREATE FUNCTION platform.balance(i platform.invoice) RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    WITH totals AS (
        SELECT coalesce(sum(amount) FILTER(WHERE kind='payment'),0) paid,
            coalesce(sum(amount) FILTER(WHERE kind='credit'),0) credited,
            coalesce(sum(amount) FILTER(WHERE kind='refund'),0) refunded,
            coalesce(sum(amount) FILTER(WHERE kind='chargeback'),0) lost,
            coalesce(sum(amount) FILTER(WHERE kind='processor'),0) fees,
            coalesce(sum(CASE WHEN kind='dispute' THEN amount WHEN kind IN ('release','chargeback') THEN -amount ELSE 0 END),0) held,
            coalesce(sum(CASE WHEN kind='payout' THEN amount WHEN kind='clawback' THEN -amount ELSE 0 END),0) settled
        FROM platform.journal WHERE account=i.account AND invoice_id=i.id
    ) SELECT to_jsonb(t) || jsonb_build_object('due',i.total-paid-credited,
        'net_revenue',paid-refunded-lost-fees-round((paid-refunded-lost)*i.tax_bps/(10000+i.tax_bps)),
        'available',paid-refunded-lost-held,'net',paid-refunded-lost-fees,
        'unsettled',paid-refunded-lost-fees-settled-held) FROM totals t
$$;
CREATE FUNCTION platform.transfer(i platform.invoice,src uuid,k text,dr text,cr text,n bigint)
RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    IF n<>0 THEN
        INSERT INTO platform.journal(account,invoice_id,source_id,kind,debit,credit,amount)
        VALUES(i.account,i.id,src,k,dr,cr,n);
    END IF;
END $$;
CREATE FUNCTION platform.activate(i platform.invoice,basis_name text) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog AS $$
BEGIN
    UPDATE platform.subscription SET phase='current',boundary=i.renewal WHERE account=i.account AND cycle=i.cycle
        AND phase IN ('ready','open','grace','suspended');
    IF NOT FOUND THEN RAISE no_data_found; END IF;
    INSERT INTO platform.provisioned(account,recipient,basis)
        SELECT id,owner_id,basis_name FROM platform.account WHERE id=i.account ON CONFLICT DO NOTHING;
END $$;

ALTER FUNCTION platform.effective(platform.account) RENAME TO catalog_features;
CREATE FUNCTION platform.effective(a platform.account) RETURNS text[] LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT CASE WHEN EXISTS(SELECT FROM platform.subscription s WHERE s.account=a.id AND s.phase NOT IN ('trial','current','grace'))
        THEN ARRAY[]::text[] ELSE platform.catalog_features(a) END
$$;
ALTER FUNCTION platform.directory() RENAME TO catalog_directory;
CREATE FUNCTION platform.directory() RETURNS jsonb LANGUAGE sql STABLE SET search_path=pg_catalog AS $$
    SELECT platform.catalog_directory() || jsonb_build_object(
        'subscriptions',ARRAY(SELECT to_jsonb(s)||jsonb_build_object('provisioned',v.basis,
            'usage',coalesce((SELECT sum(units*rate) FROM platform.meter WHERE account=s.account AND cycle=s.cycle),0))
            FROM platform.subscription s LEFT JOIN platform.provisioned v USING(account) ORDER BY s.account),
        'invoices',ARRAY(SELECT to_jsonb(i)||platform.balance(i) FROM platform.invoice i ORDER BY i.issued DESC,i.id),
        'meter',ARRAY(SELECT to_jsonb(m) FROM platform.meter m ORDER BY m.id),
        'payments',ARRAY(SELECT to_jsonb(x)||jsonb_build_object('matched',r.matched,'recorded',r.recorded)
            FROM platform.instruction x LEFT JOIN platform.receipt r USING(id) ORDER BY x.created DESC),
        'ledger',ARRAY(SELECT to_jsonb(j) FROM platform.journal j ORDER BY recorded DESC,id))
$$;

CREATE FUNCTION platform.issue(s platform.subscription) RETURNS platform.invoice
LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE
    a platform.account; d platform.coupon; i platform.invoice;
    gross bigint; metered bigint; reduction bigint; taxes bigint;
BEGIN
    IF s.phase<>'ready' THEN RAISE no_data_found; END IF;
    SELECT * INTO STRICT a FROM platform.account WHERE id=s.account;
    SELECT CASE a.cadence WHEN 'monthly' THEN monthly ELSE annual END INTO STRICT gross FROM platform.plan WHERE id=a.plan_id;
    SELECT coalesce(sum(units*rate),0) INTO metered FROM platform.meter WHERE account=a.id AND cycle=s.cycle;
    SELECT * INTO d FROM platform.coupon WHERE account_id=a.id AND NOT revoked FOR UPDATE;
    reduction := round(gross*coalesce(d.percent,0)/100);
    taxes := round((gross-reduction+metered)::numeric*s.tax_bps/10000);
    INSERT INTO platform.invoice(account,cycle,plan_id,cadence,issued,renewal,fee,usage_fee,coupon_ref,
        coupon_version,coupon_duration,coupon_cycle,coupon_cycles,percent,discount,tax_bps,tax,total)
        VALUES(a.id,s.cycle,a.plan_id,a.cadence,s.today,
            s.today+CASE a.cadence WHEN 'monthly' THEN interval '1 month' ELSE interval '1 year' END,
            gross,metered,d.id,d.version_id,d.duration,d.consumed+1,d.cycles,coalesce(d.percent,0),reduction,s.tax_bps,taxes,gross+metered-reduction+taxes)
        RETURNING * INTO i;
    IF d.id IS NOT NULL THEN
        UPDATE platform.coupon SET consumed=consumed+1,
            revoked=(duration='once' OR (duration='recurring' AND consumed+1>=cycles)) WHERE id=d.id;
    END IF;
    PERFORM platform.transfer(i,i.id,'subscription','receivable','subscription',gross);
    PERFORM platform.transfer(i,i.id,'usage','receivable','usage',metered);
    PERFORM platform.transfer(i,i.id,'discount','discount','receivable',reduction);
    PERFORM platform.transfer(i,i.id,'tax','receivable','tax payable',taxes);
    IF i.total=0 THEN
        PERFORM platform.activate(i,'waived');
    ELSE
        UPDATE platform.subscription SET phase='open',boundary=s.today+7 WHERE account=a.id;
    END IF;
    RETURN i;
END $$;

-- Existing two-minute preview and confirmation protocol calls this dispatcher under the catalog lock.
ALTER FUNCTION platform.apply_business(jsonb) RENAME TO apply_catalog;
CREATE FUNCTION platform.apply_business(b jsonb) RETURNS jsonb LANGUAGE plpgsql SET search_path=pg_catalog AS $$
DECLARE
    op text := b->>'kind'; target uuid := (b->>'account')::uuid;
    a platform.account; s platform.subscription; i platform.invoice; x platform.instruction;
    m platform.meter; bal jsonb; report jsonb; rid uuid := (b->>'request')::uuid;
    n bigint := (b->>'amount')::bigint; due bigint; available bigint; held bigint;
    expected bigint; fee bigint := 0; event text := b->>'event'; start_day date;
BEGIN
    IF op='provision' THEN
        report := platform.apply_catalog(b||jsonb_build_object('kind','create'));
        target := (report->>'resource')::uuid;
    END IF;
    IF target IS NOT NULL THEN
        SELECT * INTO STRICT a FROM platform.account WHERE id=target FOR UPDATE;
        SELECT * INTO s FROM platform.subscription WHERE account=target FOR UPDATE;
    END IF;
    IF op NOT IN ('provision','enroll','advance','invoice','cancel','reactivate','switch','meter','reverse','simulate','credit','redeliver') THEN
        IF op IN ('lifecycle','transfer') AND EXISTS(SELECT FROM platform.instruction y
            LEFT JOIN platform.receipt r USING(id) WHERE y.account=target AND r.id IS NULL) THEN RAISE no_data_found; END IF;
        IF s.account IS NOT NULL AND (op='contract' OR (op='lifecycle' AND b->>'status'='archived' AND s.phase<>'cancelled')
            OR (op IN ('coupon','amend') AND (s.next_plan IS NOT NULL OR s.phase='cancelled'))) THEN RAISE no_data_found; END IF;
        IF op='delete' THEN
            PERFORM FROM platform.support_link WHERE account=target AND hold FOR SHARE;
            IF FOUND OR EXISTS(SELECT FROM platform.invoice z WHERE z.coupon_ref=(b->>'ref')::uuid
                AND (platform.balance(z)->>'held')::bigint>0) THEN RAISE no_data_found; END IF;
        END IF;
        IF op='delete' AND EXISTS(SELECT FROM platform.invoice z JOIN platform.instruction y ON y.invoice_id=z.id
            LEFT JOIN platform.receipt r ON r.id=y.id WHERE z.coupon_ref=(b->>'ref')::uuid AND r.id IS NULL) THEN RAISE no_data_found; END IF;
        report := platform.apply_catalog(b);
        IF op='amend' THEN UPDATE platform.coupon SET version_id=gen_random_uuid(),consumed=0 WHERE id=(b->>'ref')::uuid; END IF;
        IF op IN ('coupon','amend') AND s.phase IN ('trial','ready') THEN
            SELECT coalesce(sum(units*rate),0) INTO n FROM platform.meter WHERE account=target AND cycle=s.cycle;
            due := (report->>'net')::bigint+n;
            fee := round(due::numeric*s.tax_bps/10000);
            report := report || jsonb_build_object('usage_fee',n,'tax',fee,'total',due+fee,'cycle',s.cycle);
        END IF;
        RETURN report;
    END IF;
    IF a.status<>'active' OR NOT EXISTS(SELECT FROM platform.recipient WHERE id=a.owner_id AND verified)
        THEN RAISE no_data_found; END IF;
    IF op='redeliver' THEN
        SELECT * INTO STRICT x FROM platform.instruction WHERE id=rid AND account=target
            AND NOT EXISTS(SELECT FROM platform.receipt WHERE id=rid);
        RETURN jsonb_build_object('resource',rid,'workspace',a.name,'event',x.kind,'amount',x.amount);
    END IF;
    IF EXISTS(SELECT FROM platform.instruction y LEFT JOIN platform.receipt r USING(id)
        WHERE y.account=target AND r.id IS NULL) THEN RAISE no_data_found; END IF;
    report := jsonb_build_object('workspace',a.name,'resource',a.id);
    IF op IN ('enroll','provision') THEN
        start_day := (transaction_timestamp() AT TIME ZONE 'UTC')::date;
        INSERT INTO platform.subscription(account,phase,today,boundary,tax_bps,fee_bps)
        VALUES(a.id,CASE WHEN (a.trial_end AT TIME ZONE 'UTC')::date>start_day THEN 'trial' ELSE 'ready' END,
               start_day,greatest(start_day,(a.trial_end AT TIME ZONE 'UTC')::date),(b->>'tax_bps')::int,(b->>'fee_bps')::int)
        RETURNING * INTO s;
        IF s.phase='trial' THEN
            INSERT INTO platform.provisioned(account,recipient,basis) VALUES(a.id,a.owner_id,'trial');
        END IF;
        RETURN report || jsonb_build_object('phase',s.phase,'boundary',s.boundary);
    END IF;
    IF s.account IS NULL THEN RAISE no_data_found; END IF;
    CASE op
    WHEN 'advance' THEN
        IF s.phase IN ('open','grace') THEN
            UPDATE platform.subscription SET phase='suspended',today=boundary WHERE account=target;
        ELSIF s.phase IN ('trial','current') THEN
            IF s.next_plan IS NOT NULL THEN
                UPDATE platform.account SET plan_id=s.next_plan,cadence=s.next_cadence WHERE id=target;
            END IF;
            UPDATE platform.subscription SET phase='ready',today=boundary,cycle=cycle+CASE WHEN phase='current' THEN 1 ELSE 0 END,
                grace_eligible=true,next_plan=NULL,next_cadence=NULL WHERE account=target;
        ELSE RAISE no_data_found; END IF;
    WHEN 'cancel' THEN
        IF s.phase NOT IN ('trial','ready','current') OR EXISTS(SELECT FROM platform.meter WHERE account=target
            AND cycle=s.cycle AND s.phase<>'current' GROUP BY category HAVING sum(units)<>0) THEN RAISE no_data_found; END IF;
        UPDATE platform.subscription SET phase='cancelled',grace_eligible=false,next_plan=NULL,next_cadence=NULL WHERE account=target;
        UPDATE platform.coupon SET revoked=true WHERE account_id=target AND NOT revoked;
    WHEN 'reactivate' THEN
        IF s.phase<>'cancelled' THEN RAISE no_data_found; END IF;
        UPDATE platform.subscription SET phase='ready',today=boundary,cycle=cycle+1 WHERE account=target;
    WHEN 'switch' THEN
        IF s.phase NOT IN ('trial','current') OR EXISTS(SELECT FROM platform.coupon WHERE account_id=target AND NOT revoked)
            THEN RAISE no_data_found; END IF;
        UPDATE platform.subscription SET next_plan=(b->>'plan')::uuid,next_cadence=b->>'cadence' WHERE account=target;
        SELECT report || jsonb_build_object('fee',CASE b->>'cadence' WHEN 'monthly' THEN monthly ELSE annual END)
            INTO STRICT report FROM platform.plan WHERE id=(b->>'plan')::uuid;
    WHEN 'meter','reverse' THEN
        IF s.phase NOT IN ('ready','trial') THEN RAISE no_data_found; END IF;
        IF op='meter' THEN
            INSERT INTO platform.meter(id,account,cycle,category,units,rate) VALUES(rid,target,s.cycle,b->>'category',(b->>'units')::int,
                CASE b->>'category' WHEN 'AI' THEN 3 WHEN 'Voice' THEN 200 WHEN 'Messaging' THEN 50 WHEN 'Storage' THEN 100 WHEN 'API' THEN 1 END)
                RETURNING * INTO m;
        ELSE
            INSERT INTO platform.meter(id,account,cycle,category,units,rate,reversal)
                SELECT rid,target,s.cycle,category,-units,rate,id FROM platform.meter WHERE id=(b->>'ref')::uuid AND account=target
                    AND cycle=s.cycle AND reversal IS NULL RETURNING * INTO STRICT m;
        END IF;
        report := report || jsonb_build_object('resource',rid,'usage_fee',m.units*m.rate);
    WHEN 'invoice' THEN
        IF (b->>'cycle')::int IS DISTINCT FROM s.cycle THEN RAISE no_data_found; END IF;
        i := platform.issue(s);
        report := report || jsonb_build_object('resource',i.id,'fee',i.fee,'discount',i.discount,'usage_fee',i.usage_fee,
            'tax',i.tax,'total',i.total,'renewal',i.renewal,'cycle',i.cycle,'percentage',i.percent,'term',i.coupon_duration,
            'cycles',i.coupon_cycles,'application',i.coupon_cycle,'cadence',i.cadence);
    WHEN 'credit','simulate' THEN
        SELECT * INTO STRICT i FROM platform.invoice WHERE account=target AND id=(b->>'invoice')::uuid;
        bal := platform.balance(i);
        due := (bal->>'due')::bigint; available := (bal->>'available')::bigint; held := (bal->>'held')::bigint;
        IF op='credit' THEN
            IF n IS NULL OR n<=0 OR n>due THEN RAISE no_data_found; END IF;
            PERFORM platform.transfer(i,rid,'credit','credits','receivable',n);
            IF n=due THEN PERFORM platform.activate(i,'credited'); END IF;
        ELSE
            -- A discrepancy must be reconciled to the unchanged amount before further adjustments.
            IF event<>'payout' AND EXISTS(SELECT FROM platform.instruction y JOIN platform.receipt r USING(id)
                WHERE y.invoice_id=i.id AND NOT r.matched AND NOT EXISTS(
                    SELECT FROM platform.instruction z JOIN platform.receipt q USING(id)
                    WHERE z.invoice_id=i.id AND z.kind='payout' AND q.matched AND q.recorded>r.recorded))
                THEN RAISE no_data_found; END IF;
            CASE event
            WHEN 'payment','failure' THEN
                IF due<=0 OR i.cycle<>s.cycle OR s.phase NOT IN ('open','grace','suspended') THEN RAISE no_data_found; END IF;
                n:=due;
                IF event='payment' THEN fee:=round(n::numeric*s.fee_bps/10000); END IF;
            WHEN 'refund','dispute' THEN
                IF n IS NULL OR n<=0 OR n>available OR held<>0 THEN RAISE no_data_found; END IF;
            WHEN 'release','chargeback' THEN
                IF held<=0 THEN RAISE no_data_found; END IF;
                n:=held;
            WHEN 'payout' THEN
                expected := (bal->>'unsettled')::bigint;
                IF expected=0 OR held<>0 THEN RAISE no_data_found; END IF;
                n := coalesce(n,expected);
            ELSE RAISE no_data_found;
            END CASE;
            INSERT INTO platform.instruction(id,account,invoice_id,kind,amount,expected,fee)
                VALUES(rid,target,i.id,event,n,coalesce(expected,n),fee);
        END IF;
        report := report || jsonb_build_object('resource',rid,'amount',n,'processor',fee,'expected',expected,'cycle',i.cycle);
    ELSE RAISE no_data_found;
    END CASE;
    SELECT * INTO STRICT s FROM platform.subscription WHERE account=target;
    RETURN report || jsonb_build_object('phase',s.phase,'boundary',s.boundary);
END $$;

-- Provider adapter: a reviewed request is the only possible source of event facts.
CREATE FUNCTION platform.simulation_payload(request_id uuid) RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog AS $$
    SELECT to_jsonb(x) - 'created' || jsonb_build_object('merchant',i.merchant,'currency',i.currency,'environment','local')
    FROM platform.instruction x JOIN platform.invoice i ON (i.account,i.id)=(x.account,x.invoice_id) WHERE x.id=request_id
$$;
CREATE FUNCTION platform.accept_simulation(event_ref uuid, payload jsonb) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog AS $$
DECLARE
    x platform.instruction;
    i platform.invoice;
    match boolean;
BEGIN
    PERFORM FROM platform.catalog FOR UPDATE;
    SELECT * INTO x FROM platform.instruction WHERE id=(payload->>'id')::uuid;
    IF NOT FOUND OR event_ref IS NULL OR payload IS DISTINCT FROM platform.simulation_payload(x.id) THEN RETURN 'rejected'; END IF;
    IF EXISTS(SELECT FROM platform.receipt WHERE event_id=event_ref AND id<>x.id) THEN RETURN 'rejected'; END IF;
    IF EXISTS(SELECT FROM platform.receipt WHERE id=x.id) THEN RETURN 'duplicate'; END IF;
    SELECT * INTO STRICT i FROM platform.invoice WHERE account=x.account AND id=x.invoice_id;
    match := x.amount=x.expected;
    INSERT INTO platform.receipt(id,event_id,matched) VALUES(x.id,event_ref,match);
    IF match THEN
        CASE x.kind
        WHEN 'payment' THEN
            PERFORM platform.transfer(i,x.id,'payment','clearing','receivable',x.amount);
            PERFORM platform.transfer(i,x.id,'processor','processing fees','clearing',x.fee);
            PERFORM platform.activate(i,'paid');
        WHEN 'failure' THEN
            UPDATE platform.subscription SET phase='grace' WHERE account=x.account AND phase='open'
                AND grace_eligible;
        WHEN 'refund' THEN PERFORM platform.transfer(i,x.id,'refund','refunds','clearing',x.amount);
        WHEN 'dispute' THEN PERFORM platform.transfer(i,x.id,'dispute','disputed','clearing',x.amount);
        WHEN 'release' THEN PERFORM platform.transfer(i,x.id,'release','clearing','disputed',x.amount);
        WHEN 'chargeback' THEN PERFORM platform.transfer(i,x.id,'chargeback','chargebacks','disputed',x.amount);
        WHEN 'payout' THEN
            IF x.amount>0 THEN PERFORM platform.transfer(i,x.id,'payout','platform merchant','clearing',x.amount);
            ELSE PERFORM platform.transfer(i,x.id,'clawback','clearing','platform merchant',-x.amount); END IF;
        END CASE;
    END IF;
    UPDATE platform.catalog SET revision=gen_random_uuid();
    DELETE FROM platform.review;
    RETURN CASE WHEN match THEN 'recorded' ELSE 'mismatch' END;
END $$;
GRANT USAGE ON SCHEMA platform TO of_sim_receipt;
GRANT EXECUTE ON FUNCTION platform.simulation_payload(uuid),platform.accept_simulation(uuid,jsonb) TO of_sim_receipt;
COMMIT;
