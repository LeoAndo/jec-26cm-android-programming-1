'use strict';

const byId = (id) => document.getElementById(id);
const hero = byId('hero');
const duration = byId('duration');
const amount = byId('amount');
const amountNumber = byId('amount-number');
const choice = byId('choice');
const code = byId('code');
const reducedMotion = matchMedia('(prefers-reduced-motion: reduce)');
const buttons = [...document.querySelectorAll('button[data-preset]')];
const settings = new Map();
let selectedButton;
let fileVersion = 0;
let currentImage = templateImages.cat;

for (const button of buttons) {
  const id = button.dataset.preset;
  const fields = byId('settings-' + id);
  const firstOption = fields.querySelector('[data-option]');
  settings.set(id, {
    duration: 750,
    amount: Number(fields.dataset.initial),
    option: firstOption ? firstOption.dataset.option : 'default'
  });

  const thumbnail = document.createElement('span');
  thumbnail.className = 'thumb';
  const image = new Image();
  image.alt = '';
  image.src = currentImage;
  thumbnail.append(image);
  button.prepend(thumbnail);
  button.addEventListener('click', () => {
    selectMotion(button);
    previewChange();
  });
}
hero.src = currentImage;
selectMotion(buttons.find(button => button.dataset.preset === location.hash.slice(1))
  || buttons.find(button => button.dataset.preset === 'rotate'));

function selectMotion(button) {
  if (selectedButton) {
    selectedButton.querySelector('img').getAnimations().forEach(animation => animation.cancel());
  }
  selectedButton = button;
  const id = button.dataset.preset;
  const fields = byId('settings-' + id);
  const state = settings.get(id);
  for (const other of buttons) {
    other.setAttribute('aria-pressed', String(button === other));
  }
  byId('now').textContent = button.querySelector('.name').textContent;
  byId('amount-label').textContent = fields.querySelector('.amount-name').textContent;
  byId('amount-hint').textContent = fields.querySelector('.amount-hint').textContent;
  byId('amount-value').textContent = fields.dataset.unit;
  for (const input of [amount, amountNumber]) {
    input.min = fields.dataset.min;
    input.max = fields.dataset.max;
  }
  const optionName = fields.querySelector('.option-name');
  byId('opt').hidden = !optionName;
  choice.replaceChildren();
  if (optionName) {
    byId('opt-label').textContent = optionName.textContent;
    for (const item of fields.querySelectorAll('[data-option]')) {
      choice.add(new Option(item.textContent, item.dataset.option));
    }
    choice.value = state.option;
  }
  updateValues();
}

function updateValues() {
  const id = selectedButton.dataset.preset;
  const state = settings.get(id);
  duration.value = state.duration;
  byId('time').value = state.duration + ' ms (' + (state.duration / 1000).toFixed(2) + ' s)';
  amount.value = state.amount;
  if (amountNumber.valueAsNumber !== state.amount) amountNumber.value = state.amount;
  byId('param-code').textContent = motionParameters(id, state);
  code.textContent = motionJava(id, state);
  byId('status').textContent = '';
  hero.getAnimations().forEach(animation => animation.cancel());
}

function play() {
  const id = selectedButton.dataset.preset;
  const state = settings.get(id);
  for (const image of [hero, selectedButton.querySelector('img')]) {
    image.getAnimations().forEach(animation => animation.cancel());
    image.animate(motionFrames(id, state), {duration: state.duration, easing: 'ease-in-out'});
  }
}

function previewChange() {
  if (!reducedMotion.matches) play();
}

byId('replay').addEventListener('click', play);
duration.addEventListener('input', () => {
  settings.get(selectedButton.dataset.preset).duration = duration.valueAsNumber;
  updateValues();
});
duration.addEventListener('change', previewChange);
amount.addEventListener('input', () => {
  settings.get(selectedButton.dataset.preset).amount = amount.valueAsNumber;
  updateValues();
});
amount.addEventListener('change', previewChange);
amountNumber.addEventListener('input', () => {
  if (!Number.isInteger(amountNumber.valueAsNumber) || !amountNumber.validity.valid) return;
  settings.get(selectedButton.dataset.preset).amount = amountNumber.valueAsNumber;
  updateValues();
});
amountNumber.addEventListener('change', () => {
  const value = amountNumber.valueAsNumber;
  if (Number.isFinite(value)) {
    settings.get(selectedButton.dataset.preset).amount =
      Math.min(Number(amount.max), Math.max(Number(amount.min), Math.round(value)));
  }
  updateValues();
  previewChange();
});
choice.addEventListener('change', () => {
  settings.get(selectedButton.dataset.preset).option = choice.value;
  updateValues();
  previewChange();
});

byId('file').addEventListener('change', async event => {
  const file = event.target.files[0];
  if (!file) return;
  const version = ++fileVersion;
  event.target.value = '';
  byId('error').textContent = '';
  const url = URL.createObjectURL(file);
  try {
    const signature = new Uint8Array(await file.slice(0, 8).arrayBuffer());
    if (![137, 80, 78, 71, 13, 10, 26, 10].every((value, i) => value === signature[i])) {
      throw new Error('PNG signature');
    }
    const image = new Image();
    image.src = url;
    await image.decode();
    if (version !== fileVersion) {
      URL.revokeObjectURL(url);
      return;
    }
    hero.src = url;
    for (const button of buttons) button.querySelector('img').src = url;
    if (currentImage !== templateImages.cat) URL.revokeObjectURL(currentImage);
    currentImage = url;
    byId('filename').textContent = file.name;
    updateValues();
  } catch {
    URL.revokeObjectURL(url);
    if (version === fileVersion) byId('error').textContent = byId('bad-png').textContent;
  }
});

byId('copy').addEventListener('click', async () => {
  try {
    await navigator.clipboard.writeText(code.textContent);
    byId('status').textContent = byId('copied').textContent;
  } catch {
    const range = document.createRange();
    range.selectNodeContents(code);
    const selection = getSelection();
    selection.removeAllRanges();
    selection.addRange(range);
    byId('status').textContent = byId('manual-copy').textContent;
  }
});
