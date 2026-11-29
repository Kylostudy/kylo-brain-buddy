import React from 'react';
import {Composition, registerRoot} from 'remotion';
import {Master} from './Master';
import {sceneAt} from './timing';
import type {MasterProps} from './theme';

const defaults: MasterProps = {exam:'ielts', language:'en', direction:'ltr', texts:{cta:'Try it free for 14 days!',slogan:'Your AI tutor',domain:'kylo.study',practice_label:'practice feedback, not an official result',labels:{}}, sceneFrames:[144,141,121,119,372,173,157], goldStart:1070, blackStart:1167, dogAsset:'brand/kylo-dog.png', subtitles:[]};
function Root() {
  return <Composition id="ExamSituations" component={Master} width={1080} height={1920} fps={30}
    durationInFrames={1227} defaultProps={defaults} calculateMetadata={({props}) => {
      sceneAt(0, props.sceneFrames);
      return {durationInFrames: props.sceneFrames.reduce((a, b) => a + b, 0), props};
    }}/>;
}
registerRoot(Root);
