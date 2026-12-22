'use strict';
function motionFrames(id, s) {
  const amount = s.amount;
  const ratio = amount / 100;
  const fadingTransform = (from, to) => [
    { transform: from, opacity: 1 }, { transform: to, opacity: 0 }
  ];
  switch (id) {
    case 'fade':
      return [{ opacity: 1 }, { opacity: ratio }];
    case 'slide': {
      const horizontal = s.option === 'left' || s.option === 'right';
      const negative = s.option === 'up' || s.option === 'left';
      const axis = horizontal ? 'translateX' : 'translateY';
      return fadingTransform(axis + '(0%)', axis + '(' + (negative ? -amount : amount) + '%)');
    }
    case 'zoom':
      return fadingTransform('scale(1)', 'scale(' + (s.option === 'in' ? 1 + ratio : 1 - ratio) + ')');
    case 'rotate':
      return fadingTransform('rotate(0deg)', 'rotate(' + (s.option === 'cw' ? amount : -amount) + 'deg)');
    case 'bounce':
      return [0, -0.75 * amount, -amount, -0.75 * amount, 0]
        .map(y => ({ transform: 'translateY(' + y + '%)' }));
    case 'pulse':
      return [1, 1 + ratio, 1].map(scale => ({ transform: 'scale(' + scale + ')' }));
    default:
      throw new RangeError('未対応のアニメーションです。');
  }
}

function motionParameters(id, s) {
  if (!Number.isSafeInteger(s.duration) || s.duration <= 0 || !Number.isSafeInteger(s.amount)) {
    throw new RangeError('再生時間と調整値には整数を指定してください。');
  }
  const params = ['int durationMs = ' + s.duration + '; // 再生時間（ミリ秒）'];
  function addInt(name, description) {
    params.push('int ' + name + ' = ' + s.amount + '; // ' + description);
  }
  switch (id) {
    case 'fade':
      addInt('endOpacityPercent', '終了時の不透明度（%）');
      break;
    case 'slide':
      if (!['up','down','left','right'].includes(s.option)) throw new RangeError('移動方向を選んでください。');
      addInt('distancePercent', '移動距離（横移動は絵の幅、縦移動は高さに対する%）');
      params.push('String direction = "' + s.option + '"; // 方向（up・down・left・right）');
      break;
    case 'zoom':
      addInt('scaleChangePercent', '大きさの変化量（元の大きさに対する%）');
      params.push('boolean zoomIn = ' + (s.option === 'in') + '; // true は拡大、false は縮小');
      break;
    case 'rotate':
      addInt('rotationDegrees', '回転角度（度）');
      params.push('boolean clockwise = ' + (s.option === 'cw') + '; // true は時計回り、false は反時計回り');
      break;
    case 'bounce':
      addInt('jumpHeightPercent', '跳ねる高さ（絵の高さに対する%）');
      break;
    case 'pulse':
      addInt('pulsePercent', 'ふくらむ割合（元の大きさに対する%）');
      break;
    default:
      throw new RangeError('未対応のアニメーションです。');
  }
  return params.join('\n');
}

function motionJava(id, s) {
  const calc = [];
  const properties = [];
  const view = 'android.view.View.';
  function add(property, values) {
    properties.push('            android.animation.PropertyValuesHolder.ofFloat(\n' +
      '                    ' + property + ', ' + values + ')');
  }
  function addScale(values) {
    add(view + 'SCALE_X', values);
    add(view + 'SCALE_Y', values);
  }
  function addFade() {
    add(view + 'ALPHA', '1f, 0f');
  }
  switch (id) {
    case 'fade':
      add(view + 'ALPHA', '1f, endOpacityPercent / 100f');
      break;
    case 'slide':
      calc.push('boolean horizontal = direction.equals("left") || direction.equals("right");',
        'boolean negative = direction.equals("up") || direction.equals("left");',
        'float distance = (horizontal ? icon.getWidth() : icon.getHeight()) * distancePercent / 100f;',
        'float endPosition = negative ? -distance : distance;');
      add('horizontal ? ' + view + 'TRANSLATION_X : ' + view + 'TRANSLATION_Y', '0f, endPosition');
      addFade();
      break;
    case 'zoom':
      calc.push('float endScale = 1f + (zoomIn ? scaleChangePercent : -scaleChangePercent) / 100f;');
      addScale('1f, endScale');
      addFade();
      break;
    case 'rotate':
      calc.push('float endAngle = clockwise ? rotationDegrees : -rotationDegrees;');
      add(view + 'ROTATION', '0f, endAngle');
      addFade();
      break;
    case 'bounce':
      calc.push('float top = -icon.getHeight() * jumpHeightPercent / 100f;');
      add(view + 'TRANSLATION_Y', '0f, top * 0.75f, top, top * 0.75f, 0f');
      break;
    case 'pulse':
      calc.push('float peakScale = 1f + pulsePercent / 100f;');
      addScale('1f, peakScale, 1f');
      break;
    default:
      throw new RangeError('未対応のアニメーションです。');
  }
  return [
    motionParameters(id, s), '',
    'splashScreen.setOnExitAnimationListener(provider -> {',
    '    android.view.View icon = provider.getIconView();',
    ...calc.map(line => '    ' + line), '',
    '    android.animation.ObjectAnimator animation = android.animation.ObjectAnimator.ofPropertyValuesHolder(',
    '            icon,', properties.join(',\n') + ');',
    '    animation.setDuration(durationMs);',
    '    animation.setInterpolator(new android.view.animation.LinearInterpolator());',
    '    animation.addListener(new android.animation.AnimatorListenerAdapter() {',
    '        @Override', '        public void onAnimationEnd(android.animation.Animator animator) {',
    '            provider.remove();', '        }', '    });', '    animation.start();', '});'
  ].join('\n');
}
