/*
  ============================================================
  MOTOR DE TRADUCCION DEL SEGUIMIENTO
  ============================================================

  Aca vive la logica que decide como se traduce cada movimiento.

  NO necesitas editar este archivo. Los textos y las reglas
  estan en seguimiento-estados.js.

  Esta separado a proposito: la pagina de la tienda y la
  herramienta de auditoria (proxy-seguimiento/auditar.mjs) usan
  este mismo codigo. Asi es imposible que una diga una cosa y la
  otra diga otra.
  ============================================================
*/

(function (raiz) {
  function crear(CFG) {
    var REGEX_CHILE = armarRegex(CFG.lugaresDeChile);
    var REGEX_OCULTAS = armarRegex(CFG.ubicacionesOcultas);

    function armarRegex(palabras) {
      var lista = palabras || [];
      if (lista.length === 0) return null;

      var escapadas = lista.map(function (palabra) {
        return String(palabra).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      });
      return new RegExp('\\b(' + escapadas.join('|') + ')\\b', 'i');
    }

    /*
      SUNYOU a veces manda la ciudad en el campo de ubicacion y otras
      veces pegada al texto del movimiento, asi que se revisan los dos.
    */
    function esDeChile(lugar, texto) {
      if (!REGEX_CHILE) return false;
      return REGEX_CHILE.test(String(lugar || '') + ' ' + String(texto || ''));
    }

    function limpiarUbicacion(lugar) {
      if (!lugar) return '';
      return REGEX_OCULTAS && REGEX_OCULTAS.test(lugar) ? '' : lugar;
    }

    function lugarVisibleUps(lugar) {
      var limpio = limpiarUbicacion(lugar);
      if (!limpio) return '';
      if (/\bsantiago\b/i.test(limpio)) return 'Santiago';
      if (esDeChile(limpio, '')) return '';
      if (/\b(nunoa|ñuñoa)\b/i.test(limpio)) return '';
      if (/\bcl\b/i.test(limpio)) return '';
      return limpio;
    }

    /*
      Busca la primera regla que calce. El orden de la lista importa:
      lo mas especifico va primero.
    */
    function traducir(textoIngles, lugar) {
      var texto = String(textoIngles || '').toLowerCase();
      var reglas = CFG.eventos || [];
      var enChile = esDeChile(lugar, textoIngles);

      for (var i = 0; i < reglas.length; i++) {
        var regla = reglas[i];

        if (texto.indexOf(regla.busca) === -1) continue;
        if (regla.soloEnChile && !enChile) continue;
        if (regla.soloFueraDeChile && enChile) continue;

        return {
          es: regla.es,
          nota: regla.nota || '',
          nivel: regla.nivel || 0,
          traducido: true,
        };
      }

      return { es: CFG.eventoDesconocido, nota: '', nivel: 0, traducido: false };
    }

    function aFecha(valor) {
      if (!valor) return null;
      var texto = String(valor).trim();
      if (/^\d{4}-\d{2}-\d{2}$/.test(texto)) texto += 'T12:00:00';
      else texto = texto.replace(' ', 'T');
      var fecha = new Date(texto);
      return isNaN(fecha.getTime()) ? null : fecha;
    }

    /*
      Fecha en que el pedido salio hacia Chile. Es el punto de partida
      tanto del contador de dias como de la entrega estimada, asi los
      dos numeros siempre cuadran entre si.

      Devuelve null si el pedido todavia no ha salido.
    */
    function textoIncluye(texto, frases) {
      var lista = [].concat(frases || []);
      var lower = String(texto || '').toLowerCase();
      for (var i = 0; i < lista.length; i++) {
        if (lista[i] && lower.indexOf(String(lista[i]).toLowerCase()) !== -1) return true;
      }
      return false;
    }

    function fechaDeSalida(eventos) {
      var desde = CFG.diasEnTransito && CFG.diasEnTransito.desde;
      if (!desde) return null;

      // Los eventos vienen del mas nuevo al mas viejo, asi que el
      // punto de partida es la coincidencia mas antigua.
      for (var i = eventos.length - 1; i >= 0; i--) {
        if (String(eventos[i].original || '').toLowerCase().indexOf(desde) !== -1) {
          return aFecha(eventos[i].fecha);
        }
      }
      return null;
    }

    /*
      "En reparto" solo cuando el courier ya salio a la calle.
      Llegar a Chile o entrar a aduana no es reparto.
    */
    function salioAReparto(eventos) {
      var marcas = [
        'out for delivery',
        'delivery in progress',
        'failed attempt',
        'notice left',
        'available for pickup',
      ];
      for (var i = 0; i < eventos.length; i++) {
        if (textoIncluye(eventos[i].original, marcas)) return true;
      }
      return false;
    }

    function esPedidoNumerico(origen) {
      return origen === '666post' || origen === 'guest';
    }

    /*
      En los numeros, si el ultimo movimiento es el ingreso a
      aduana, se muestra el mismo aviso que cuando Aduanas
      selecciona el pedido. SUNYOU no pasa por aca.
    */
    function esAduanaEnProceso(texto) {
      var t = String(texto || '').toLowerCase();
      if (t.indexOf('inspection') !== -1) return false;
      if (
        t.indexOf('customs clearance success') !== -1 ||
        t.indexOf('cleared customs') !== -1 ||
        t.indexOf('customs clearance completed') !== -1
      ) {
        return false;
      }
      return (
        t.indexOf('customs clearance in process') !== -1 ||
        t.indexOf('customs clearance in progress') !== -1 ||
        t.indexOf('in customs clearance') !== -1
      );
    }

    function reglaInspeccionAduana() {
      var reglas = CFG.eventos || [];
      for (var i = 0; i < reglas.length; i++) {
        if (reglas[i].busca === 'customs inspection') return reglas[i];
      }
      return null;
    }

    function traducirUps(texto, lugar) {
      var t = String(texto || '').toLowerCase();
      if (t.indexOf('shipper created a label') !== -1) {
        return { es: 'Tu pedido fue registrado', nota: '', nivel: 1, traducido: true };
      }
      if (t.indexOf('out for delivery') !== -1) {
        return {
          es: 'En camino hacia nuestro centro de despacho de La Cábala, para ser despachado hacia tu dirección.',
          nota: '',
          nivel: 4,
          traducido: true,
        };
      }
      if (t.indexOf('delivered') !== -1) {
        return {
          es: 'Llegó a nuestro centro de despacho de La Cábala, para ser despachado hacia tu dirección.',
          nota: '',
          nivel: 4,
          traducido: true,
        };
      }
      if (t.indexOf('updating plans') !== -1) {
        return {
          es: 'Estamos actualizando la planificación de tu entrega.',
          nota: '',
          nivel: 3,
          traducido: true,
        };
      }
      if (t.indexOf('forwarded to') !== -1) {
        return { es: 'En camino hacia nosotros', nota: '', nivel: 3, traducido: true };
      }
      if (t.indexOf('import scan') !== -1) {
        return { es: 'En camino hacia nosotros', nota: '', nivel: 3, traducido: true };
      }
      if (t.indexOf('export scan') !== -1) {
        return { es: 'Salida internacional registrada', nota: '', nivel: 3, traducido: true };
      }
      if (t.indexOf('arrived at facility') !== -1) {
        return {
          es: lugarVisibleUps(lugar)
            ? 'Llegó a un centro de distribución'
            : 'En camino hacia nosotros',
          nota: '',
          nivel: 3,
          traducido: true,
        };
      }
      if (t.indexOf('departed from facility') !== -1) {
        return { es: 'En camino hacia nosotros', nota: '', nivel: 3, traducido: true };
      }
      return { es: 'En camino hacia nosotros', nota: '', nivel: 3, traducido: true };
    }

    function etapasVisibles(alcanzado, eventos, origen) {
      var etapas = CFG.etapas || [];
      if (origen === 'ups') {
        if (alcanzado < 4) return etapas;
        return etapas.map(function (etapa) {
          if (etapa.nivel !== 4) return etapa;
          return { nivel: etapa.nivel, nombre: 'Llegando' };
        });
      }
      if (!esPedidoNumerico(origen) || alcanzado < 4 || salioAReparto(eventos)) return etapas;
      return etapas.map(function (etapa) {
        if (etapa.nivel !== 4) return etapa;
        return { nivel: etapa.nivel, nombre: 'En Chile' };
      });
    }

    function calcularDias(eventos, entregado, inicio) {
      var cfg = CFG.diasEnTransito;
      if (!cfg || !inicio) return '';

      var fin = entregado ? aFecha(eventos[0] && eventos[0].fecha) || new Date() : new Date();
      var dias = Math.floor((fin - inicio) / 86400000);

      if (dias <= 0) return entregado ? '' : cfg.hoy || '';

      if (entregado) {
        return dias === 1
          ? cfg.entregadoUnDia || ''
          : String(cfg.entregadoVarios || '').replace('{dias}', dias);
      }
      return dias === 1 ? cfg.unDia || '' : String(cfg.varios || '').replace('{dias}', dias);
    }

    function sumarDias(fecha, dias) {
      var copia = new Date(fecha.getTime());
      copia.setDate(copia.getDate() + dias);
      return copia;
    }

    /*
      Ventana de entrega estimada.

      Si aduana ya libero el paquete, se cuenta desde ese movimiento
      con la ventana corta (3-4 dias). Si no, se usa la de viaje
      internacional (9-16 dias desde Acceptance).
    */
    function calcularEstimado(eventos, entregado, origen, entregaDesde) {
      if (!entregado) {
        var esperaAduana = textoEsperaRevisionAduana(eventos, origen);
        if (esperaAduana) return { texto: esperaAduana, atrasado: true };
      }

      if (origen === 'ups') return estimadoUps(entregaDesde, eventos);
      if (esPedidoNumerico(origen)) return estimado666(eventos, entregado);

      var cfg = CFG.entregaEstimada;
      if (!cfg || entregado) return null;

      var pivote = fechaPivoteEstimado(eventos);
      if (!pivote || !pivote.fecha) return null;

      var min = Number(pivote.minDias);
      var max = Number(pivote.maxDias);
      if (!isFinite(min) || !isFinite(max)) return null;

      var desde = sumarDias(pivote.fecha, min);
      var hasta = sumarDias(pivote.fecha, max);

      // Si ya se paso el ultimo dia del rango y el pedido no llego,
      // mostrar fechas viejas seria confuso.
      var limite = new Date(hasta.getTime());
      limite.setHours(23, 59, 59, 999);
      if (Date.now() > limite.getTime()) {
        return pivote.atrasado ? { texto: pivote.atrasado, atrasado: true } : null;
      }

      var texto = String(cfg.formato || '')
        .replace('{desde}', conDiaSemana(desde))
        .replace('{hasta}', sinDiaSemana(hasta));

      return { texto: texto, atrasado: false };
    }

    /*
      Si el seguimiento informa fecha, esa fecha es el limite
      inferior y el superior queda 10 dias despues.
      Si no informa fecha, se cuenta desde que el courier recibio
      el paquete con el plazo de los envios que ya llegaron.
    */
    function estimadoUps(entregaDesde, eventos) {
      var fecha = aFecha(entregaDesde);
      var formato = (CFG.entregaEstimada && CFG.entregaEstimada.formato) || 'entre {desde} y {hasta}';

      if (fecha) {
        var hastaInformada = sumarDias(fecha, 10);
        return {
          texto: String(formato)
            .replace('{desde}', conDiaSemana(fecha))
            .replace('{hasta}', sinDiaSemana(hastaInformada)),
          atrasado: false,
        };
      }

      if (llegoAlCentroUps(eventos)) return null;

      var cfg = CFG.entregaEstimadaUpsSinFecha;
      if (!cfg) return null;

      var salida = fechaRecepcionUps(eventos);
      if (!salida) return null;

      var min = Number(cfg.minDias);
      var max = Number(cfg.maxDias);
      if (!isFinite(min) || !isFinite(max)) return null;

      var desde = sumarDias(salida, min);
      var hasta = sumarDias(salida, max);
      var formatoSinFecha = cfg.formato || formato;
      return {
        texto: String(formatoSinFecha)
          .replace('{desde}', conDiaSemana(desde))
          .replace('{hasta}', sinDiaSemana(hasta)),
        atrasado: false,
      };
    }

    function llegoAlCentroUps(eventos) {
      for (var i = 0; i < (eventos || []).length; i++) {
        var original = String(eventos[i].original || '').toLowerCase();
        if (original.indexOf('delivered') !== -1 && original.indexOf('out for delivery') === -1) {
          return true;
        }
      }
      return false;
    }

    function fechaRecepcionUps(eventos) {
      var elegida = null;
      for (var i = 0; i < (eventos || []).length; i++) {
        var original = String(eventos[i].original || '').toLowerCase();
        if (original.indexOf('label') !== -1 || original.indexOf('has not received') !== -1) continue;
        if (
          original.indexOf('we have your package') === -1 &&
          original.indexOf('export scan') === -1 &&
          original.indexOf('arrived at facility') === -1 &&
          original.indexOf('pickup') === -1
        ) {
          continue;
        }
        var fecha = aFecha(eventos[i].fecha);
        if (!fecha) continue;
        if (!elegida || fecha < elegida) elegida = fecha;
      }
      return elegida;
    }

    /*
      666post: 12 a 29 dias desde que llego al centro en China.
      Si el rango ya paso, se mantiene la fecha. No se cambia por
      el aviso de "ya se cumplio".
    */
    function estimado666(eventos, entregado) {
      var cfg = CFG.entregaEstimada666;
      if (!cfg || entregado) return null;

      var salida = fechaDeSalida(eventos);
      if (!salida) return null;

      var min = Number(cfg.minDias);
      var max = Number(cfg.maxDias);
      if (!isFinite(min) || !isFinite(max)) return null;

      var desde = sumarDias(salida, min);
      var hasta = sumarDias(salida, max);
      var formato = cfg.formato || (CFG.entregaEstimada && CFG.entregaEstimada.formato) || '';
      var texto = String(formato)
        .replace('{desde}', conDiaSemana(desde))
        .replace('{hasta}', sinDiaSemana(hasta));

      return { texto: texto, atrasado: false };
    }

    /*
      Elige desde donde contar el estimado:
        1. Si existe "Customs Clearance Success..." → desde ahi, 3-4 dias
        2. Si no, desde Acceptance → 9-16 dias
    */
    function textoEsperaRevisionAduana(eventos, origen) {
      var cfg = (CFG.entregaEstimada || {}).enRevisionAduana;
      if (!cfg || !cfg.desde) return '';

      var desde = String(cfg.desde).toLowerCase();
      var hasta = String(cfg.hasta || 'customs clearance success').toLowerCase();
      var hayInspeccion = false;
      var hayLiberacion = false;

      for (var i = 0; i < eventos.length; i++) {
        var original = String(eventos[i].original || '').toLowerCase();
        if (
          original.indexOf(hasta) !== -1 ||
          original.indexOf('cleared customs') !== -1 ||
          original.indexOf('customs clearance completed') !== -1
        ) {
          hayLiberacion = true;
        }
        if (original.indexOf(desde) !== -1 || original.indexOf('customs inspection') !== -1) {
          hayInspeccion = true;
        }
        if (esPedidoNumerico(origen) && esAduanaEnProceso(original)) {
          hayInspeccion = true;
        }
      }

      if (hayInspeccion && !hayLiberacion) return cfg.texto || '';
      return '';
    }

    function fechaPivoteEstimado(eventos) {
      var cfg = CFG.entregaEstimada || {};
      var post = cfg.despuesDeAduana;

      if (post && post.desde) {
        // Del mas viejo al mas nuevo: la liberacion real de aduana.
        for (var i = eventos.length - 1; i >= 0; i--) {
          if (String(eventos[i].original || '').toLowerCase().indexOf(post.desde) !== -1) {
            var fechaAduana = aFecha(eventos[i].fecha);
            if (fechaAduana) {
              return {
                fecha: fechaAduana,
                minDias: post.minDias,
                maxDias: post.maxDias,
                atrasado: post.atrasado || cfg.atrasado || '',
              };
            }
          }
        }
      }

      var salida = fechaDeSalida(eventos);
      if (!salida) return null;

      return {
        fecha: salida,
        minDias: cfg.minDias,
        maxDias: cfg.maxDias,
        atrasado: cfg.atrasado || '',
      };
    }

    /*
      El locale es-CL mete una coma ("viernes, 4 de diciembre") que en
      una frase corrida se lee mal, asi que se saca.
    */
    function conDiaSemana(fecha) {
      return formatear(fecha, { weekday: 'long', day: 'numeric', month: 'long' }).replace(',', '');
    }

    function sinDiaSemana(fecha) {
      return formatear(fecha, { day: 'numeric', month: 'long' });
    }

    function formatear(fecha, opciones) {
      try {
        return fecha.toLocaleDateString('es-CL', opciones);
      } catch (error) {
        return fecha.toLocaleDateString();
      }
    }

    function buscarNumeroCorreos(eventos) {
      var cfg = CFG.correosChile;
      if (!cfg || !cfg.patron) return '';

      // Solo desde last mile. Antes el codigo de Correos aparece
      // en el texto de SUNYOU, pero el cliente aun no lo usa.
      if (cfg.mostrarDesde) {
        var gatillos = [].concat(cfg.mostrarDesde);
        var listo = false;
        for (var j = 0; j < eventos.length; j++) {
          var original = String(eventos[j].original || '').toLowerCase();
          for (var g = 0; g < gatillos.length; g++) {
            if (original.indexOf(String(gatillos[g]).toLowerCase()) !== -1) {
              listo = true;
              break;
            }
          }
          if (listo) break;
        }
        if (!listo) return '';
      }

      var regex;
      try {
        regex = new RegExp(cfg.patron);
      } catch (error) {
        return '';
      }

      for (var i = 0; i < eventos.length; i++) {
        var encontrado = String(eventos[i].original || '').match(regex);
        if (encontrado) return encontrado[0];
      }
      return '';
    }

    /*
      Toma la respuesta cruda del proxy y devuelve todo lo que la
      pagina necesita mostrar, ya traducido y ordenado.
    */
    function procesar(datos) {
      var estados = CFG.estados || {};
      var estado = datos.estado || 'notfound';
      if (estado === 'expired') estado = 'transit';
      if (datos.origen === 'ups' && (estado === 'delivered' || estado === 'pickup')) estado = 'transit';
      var entregado = estado === 'delivered';

      var eventos = (datos.eventos || []).map(function (evento) {
        var regla = datos.origen === 'ups' ? traducirUps(evento.texto, evento.lugar) : traducir(evento.texto, evento.lugar);
        var nivel = regla.nivel;

        // Si el movimiento nombra un lugar de Chile, el pedido ya
        // esta en el pais aunque el texto del courier no lo diga.
        if (datos.origen !== 'ups' && nivel < 4 && esDeChile(evento.lugar, evento.texto)) nivel = 4;

        return {
          es: regla.es,
          nota: regla.nota || evento.nota || '',
          nivel: nivel,
          traducido: regla.traducido,
          fecha: evento.fecha,
          lugar: datos.origen === 'ups' ? lugarVisibleUps(evento.lugar) : limpiarUbicacion(evento.lugar),
          original: evento.texto,
        };
      });

      if (
        esPedidoNumerico(datos.origen) &&
        eventos.length &&
        esAduanaEnProceso(eventos[0].original)
      ) {
        var inspeccion = reglaInspeccionAduana();
        if (inspeccion) {
          eventos[0].es = inspeccion.es;
          eventos[0].nota = inspeccion.nota || '';
          eventos[0].nivel = inspeccion.nivel || 4;
          eventos[0].traducido = true;
        }
      }

      var alcanzado = eventos.reduce(function (maximo, evento) {
        return Math.max(maximo, evento.nivel);
      }, 0);

      if (entregado) alcanzado = 5;

      var info =
        estados[estado] ||
        estados.notfound || { titulo: 'Envio en curso', bajada: '', color: 'gris' };

      // El courier manda "transit" igual cuando el paquete viene
      // viajando y cuando ya esta en Chile. Si los movimientos
      // muestran que llego, se usa el texto que corresponde.
      if (estado === 'transit' && alcanzado >= 4) {
        if (esPedidoNumerico(datos.origen)) {
          var enAduana = eventos.some(function (evento) {
            var original = String(evento.original || '').toLowerCase();
            return (
              original.indexOf('customs clearance') !== -1 ||
              original.indexOf('customs inspection') !== -1
            );
          });
          var aduanaLiberada = eventos.some(function (evento) {
            var original = String(evento.original || '').toLowerCase();
            return (
              original.indexOf('customs clearance success') !== -1 ||
              original.indexOf('cleared customs') !== -1
            );
          });
          var conBlue = eventos.some(function (evento) {
            var original = String(evento.original || '').toLowerCase();
            return original.indexOf('last-mile') !== -1 || original.indexOf('last mile') !== -1;
          });
          if (conBlue && (!enAduana || aduanaLiberada) && estados.transitConBlue) {
            info = estados.transitConBlue;
          } else {
            info = (enAduana ? estados.transitEnChile666 : estados.transitAterrizo666) || info;
          }
        } else if (datos.origen !== 'ups' && estados.transitEnChile) {
          info = estados.transitEnChile;
        }
      }

      if (datos.origen === 'ups') {
        var llegoAlCentro = eventos.some(function (evento) {
          var original = String(evento.original || '').toLowerCase();
          return original.indexOf('delivered') !== -1 && original.indexOf('out for delivery') === -1;
        });
        var vaAlCentro = eventos.some(function (evento) {
          return String(evento.original || '').toLowerCase().indexOf('out for delivery') !== -1;
        });
        if (llegoAlCentro) {
          info = {
            titulo: 'Llegó a nuestro centro de despacho',
            bajada:
              'Llegó a nuestro centro de despacho de La Cábala, para ser despachado hacia tu dirección.',
            color: 'azul',
          };
        } else if (vaAlCentro) {
          info = {
            titulo: 'Tu pedido ya esta llegando',
            bajada:
              'En camino hacia nuestro centro de despacho de La Cábala, para ser despachado hacia tu dirección.',
            color: 'azul',
          };
        } else if (alcanzado >= 2) {
          info = {
            titulo: 'En camino hacia nosotros',
            bajada: 'Tu pedido va en camino hacia nosotros.',
            color: 'azul',
          };
        }
      }

      var salida = fechaDeSalida(eventos);

      return {
        numero: datos.numero || '',
        estado: estado,
        entregado: entregado,
        info: info,
        eventos: eventos,
        alcanzado: alcanzado,
        etapas: etapasVisibles(alcanzado, eventos, datos.origen),
        dias: calcularDias(eventos, entregado, salida),
        estimado: calcularEstimado(eventos, entregado, datos.origen, datos.entregaDesde),
        entregaLocal: datos.entregaLocal && datos.entregaLocal.numero ? datos.entregaLocal : null,
        numeroCorreos: buscarNumeroCorreos(eventos),
        sinTraducir: eventos.filter(function (evento) {
          return !evento.traducido;
        }),
      };
    }

    return { procesar: procesar, traducir: traducir, esDeChile: esDeChile, aFecha: aFecha };
  }

  raiz.SEGUIMIENTO_MOTOR = { crear: crear };
})(typeof window !== 'undefined' ? window : globalThis);
