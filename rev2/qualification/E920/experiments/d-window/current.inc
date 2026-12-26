                    if(rel1>=-edge && rel0<=50.){
                        counts(stages[2]);
                        telemetry.sample(rel0,rel1,
                            1000.*(startv.u[3]-startv.v[K_card]),
                            1000.*(endv.u[3]-endv.v[K_card]),
                            1000.*(x.i[4]+x.i[16]),1000.*(next.i[4]+next.i[16]),
                            startv.u[3],endv.u[3],startv.v[K_card],endv.v[K_card],
                            c[4]*x.v[4]+c[16]*x.v[16],c[4]*next.v[4]+c[16]*next.v[16]);
                    }
