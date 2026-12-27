// Included inside the three-node fixture. Only the phone hop is scripted.
// Keep sample identity outside the BLE payload as independent ground truth.
struct MonitorFrame {
    uint64_t oilAt, rpmAt;
    int32_t oilWord, rpmWord;
};
uint64_t stampOil = 0, stampRpm = 0, offerOil = 0, offerRpm = 0;

void simulateMonitor(std::ostream& out) {
    out << "upstream_ms,phone_period_ms,render_ms,rpm_min,pressure_min,rpm_span20_ms,pressure_span20_ms,"
           "max_oil_draw_age_ms,max_rpm_draw_age_ms,render_errors,blank_decisions,max_to_callback_ms,tail_ms,service,decision\n";
    for (const auto setting : std::array<std::array<unsigned,3>,11>{{
        {0,20,30},{20,20,30},{35,20,30},{35,30,30},{35,40,30},{35,60,30},{0,24,30},{35,24,30},{35,23,30},{35,26,30},{260,20,30}}}) {
        const auto [lag,phonePeriod,draw] = setting;
        MonitorFrame held{};
        std::vector<MonitorFrame> samples;
        std::array<RpmPanel,30> panels{};
        std::vector<MonitorFrame> callbacks;
        unsigned blanks=0, arrival=0;
        unsigned lastRpm=0, lastOil=0, errors=0;
        std::vector<std::string> images[2];
        auto first=clockMs+1;
        for(unsigned tick=0; tick<61000; ++tick) {
            advance(1);
            if(!sim::indications.empty()){
                assert(take() == std::vector<uint8_t>{4});
                config().status(phone,BLE_HS_EDONE);
            }
            if(tick%10==0) {
                const unsigned value=2500+(tick/10)%500;
                const uint8_t frame[8]={0,0,uint8_t(value),uint8_t(value>>8)};
                offerRpm=clockMs; ccaCan(0x40,frame,8);
            }
            if(tick%20==0) {
                offerOil=clockMs; ccaOil(10.f+(tick/20)%90,0);
            }
            ccaTick();
            samples.push_back({stampOil,stampRpm,channels[pressure],channels[rpm]});
            if(tick>=lag && tick%phonePeriod==0) {
                held=samples[tick-lag];
                if(tick>=1000-draw)arrival=std::max(arrival,unsigned(clockMs-held.oilAt));
                const auto a=channels[pressure], b=channels[rpm];
                channels[pressure]=held.oilWord;
                channels[rpm]=held.rpmWord;
                phoneWrite(values(),pack({pressure,rpm}));
                channels[pressure]=a; channels[rpm]=b;
            }
            callbacks.push_back(held);
            if(tick<1000-draw)continue;
            assert(held.oilAt>=first && held.rpmAt>=first);
            // Independent source clock and changing stimulus. Any
            // coalescing or queued notification carrying an older word
            // must not borrow the timestamp of a later observation.
            const auto psi=10+((held.oilAt-first)/20)%90;
            assert(held.oilWord==std::lround(psi*68.94757293));
            assert(held.rpmWord==2500+int(((held.rpmAt-first)/10)%500));

            auto panel=snapshot();
            panels[tick%draw].select(panel,clockMs);
            const auto& chosen=panel.field[rpm];
            assert(chosen.available && chosen.at>=first && chosen.at<=clockMs);
            const auto& shown=callbacks.at(chosen.at-first);
            assert(shown.rpmWord==chosen.value);
            lastRpm=std::max(lastRpm,unsigned(clockMs-shown.rpmAt));
            Lines text;
            Lines actual;
            format(panel,clockMs,actual);
            assert(std::strstr(actual[5],"OIL VIA WIRE") && !std::strstr(actual[5],"PSI"));
            // Retain the E921 counterexample at every phase and with the original
            // delays. This intentionally labels a phone value as wired in a
            // second test-only render. Only the first render is Monitor output.
            format(panel,clockMs,text,PressureSource::timedWire);
            assert(!std::strcmp(actual[6],text[6]));
            const char* oil=std::strstr(text[5],"OIL PSI ");
            assert(oil);
            char label[32];
            std::snprintf(label,sizeof(label),"%u.0",unsigned(psi));
            const bool blank=std::string(oil+8)=="--";
            if(!blank)lastOil=std::max(lastOil,unsigned(clockMs-held.oilAt));
            blanks+=blank;
            errors+=(!blank && std::string(oil+8)!=label) ||
                    std::string(text[6])!=("RPM       "+std::to_string(shown.rpmWord));
            images[0].push_back(text[6]);
            images[1].push_back(oil+8);
        }
        unsigned worst[2]={100,100},span[2]={0,0};
        for(unsigned c=0;c<2;++c)for(unsigned phase=0;phase<draw;phase++){
            unsigned bins[60]={},n=0,history[20]={};
            std::string last=images[c][phase];
            for(unsigned t=phase;t<60000;t+=draw) {
                // Never count a blank, or redisplay of the previous
                // number after a blank, as a distinct update.
                const auto& next=images[c][t+draw];
                if(next=="--" || next=="RPM       --" || next==last)continue;
                last=next;
                if(n>=19)span[c]=std::max(span[c],t-(n==19 ? 0 : history[n%20]));
                history[n++%20]=t;
                ++bins[t/1000];
            }
            span[c]=std::max(span[c],n>=20 ? 60000-history[n%20] : 60000u);
            for(unsigned i : bins)worst[c]=std::min(worst[c],i);
        }
        // Carry the same +26 ms panel phase and +8 us paired timing
        // allowance as the wired pressure sweep. 106 ms is a draw bound.
        const bool rate=std::min(worst[0],worst[1])>=20 &&
            std::max(span[0],span[1])*1000+26008<=1000000;
        // The mock stamps at the logger offer. Also challenge 10 ms
        // acquisition age and silence immediately following each write.
        const unsigned tail=arrival+10+40;
        const bool fresh=lastOil+10<=106 && tail<=106 && lastRpm<=100 && !errors;
        out<<lag<<','<<phonePeriod<<','<<draw<<','<<worst[0]<<','<<worst[1]<<','
           <<span[0]<<','<<span[1]<<','<<lastOil<<','<<lastRpm<<','<<errors<<','
           <<blanks<<','<<arrival<<','<<tail<<','
           <<(rate?"met":"miss")<<','<<(fresh?"within":"stale")<<'\n';
        assert(!errors);
        if(lag<=35 && phonePeriod<=40)assert(rate && fresh && !blanks);
        if(phonePeriod==60)assert(!rate);
        if(lag==260)assert(!fresh && lastOil>=260 && !errors);
    }
    assert(sim::connected && snapshot().phase==Phase::active);
    std::cout<<"PASS Monitor 60 s per timing, 30 phases, slow and upstream-stale controls. Phone timing remains on HOLD.\n";
}
